"""Live transcript over a WebSocket, with who spoke when at the end. Runs in a Cere sandbox.

Wire protocol, on /ws (the page at / speaks it; so does ../client.py):

  in   binary                    16 kHz mono PCM16 little-endian, any chunk size (100 ms is usual)
  in   {"type": "end"}           the recording is over: finish the lines, then find the speakers
  out  {"type": "partial", "u": <utterance start s>, "text": ...}   interim text of what is being said, about every second
  out  {"type": "line", "id", "t0", "t1", "text"}                   one per utterance, final; ids rise in time order,
                                                                    but a line may arrive before an earlier one
  out  {"type": "finishing"}                                        after end: the speakers are being found
  out  {"type": "result", "duration", "speakers": [{"label", "talk_time"}],
        "segments": [{"id", "t0", "t1", "speaker", "text"}]}         speaker is "S1", "S2", ... or null (too short to tell)

How: WebRTC's voice activity detector cuts the audio into utterances at pauses. While someone speaks, the audio of
the utterance so far is transcribed again every second (one call at a time), which is the partial text. When the
utterance ends it is transcribed once more, which is the line. At the end, each line's middle (up to 3 s) gets a
voice embedding, and lines whose voices are alike (cosine >= SAME_SPEAKER) are one speaker.

Models, through the inference gateway's native API (POST /api/v1/inference): parakeet-tdt-0.6b-v3 (speech to text)
and titanet-large (voice embeddings). In a sandbox the key is a placeholder: the egress proxy adds the real one.
Settings come from the environment: OPENAI_BASE_URL (the driver sets it; the gateway's root is taken from it) or
INFERENCE_URL, INFERENCE_API_KEY (default: OPENAI_API_KEY), PORT, SPEECH_MODEL, EMBEDDING_MODEL.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import io
import json
import math
import os
import ssl
import time
import wave
from array import array
from collections import deque
from pathlib import Path

import httpx
import numpy as np
import uvicorn
import webrtcvad
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, PlainTextResponse

RATE = 16_000
FRAME = RATE * 30 // 1000 * 2       # 30 ms of PCM16: the detector's frame
PAUSE_FRAMES = 20                   # 600 ms of silence ends an utterance
MAX_FRAMES = 500                    # 15 s: cut there anyway (keeps each request small)
MIN_SPEECH_FRAMES = 8               # under 240 ms of speech is not an utterance
MIN_DBFS = -50.0                    # quieter frames are not speech, whatever the detector says
PARTIAL_EVERY_S = 1.0
SAME_SPEAKER = 0.6                  # cosine similarity of two voices of one person (similar voices score 0.45-0.55)
EMBED_CLIP_S, EMBED_MIN_S, EMBED_BATCH = 3.0, 1.0, 8

BASE = os.environ.get("OPENAI_BASE_URL", "")
GATEWAY = (os.environ.get("INFERENCE_URL") or BASE.split("/openai/")[0]).rstrip("/")
KEY = os.environ.get("INFERENCE_API_KEY") or os.environ.get("OPENAI_API_KEY", "placeholder")
SPEECH_MODEL = os.environ.get("SPEECH_MODEL", "parakeet-tdt-0.6b-v3")
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "titanet-large")
PAGE = Path(__file__).with_name("index.html")

http: httpx.AsyncClient
stt_slots: asyncio.Semaphore        # utterances transcribed at once per process; the bucket allows 8 per model
embed_slots: asyncio.Semaphore      # embedding batches at once per process, under the same 8-per-model limit


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI):
    global http, stt_slots, embed_slots
    # In a sandbox every request goes through the egress proxy, which re-signs TLS with the CA in SSL_CERT_FILE.
    tls = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE") or None)
    http = httpx.AsyncClient(base_url=GATEWAY, headers={"Authorization": f"Bearer {KEY}"}, timeout=120, verify=tls)
    stt_slots = asyncio.Semaphore(4)
    embed_slots = asyncio.Semaphore(4)
    yield
    await http.aclose()


app = FastAPI(lifespan=lifespan)


def log(**kv) -> None:
    print(json.dumps({"t": round(time.time(), 3), **kv}), flush=True)  # no transcript text: it is private


def wav_uri(pcm: bytes) -> str:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(RATE), w.writeframes(pcm)
    return "data:audio/wav;base64," + base64.b64encode(buf.getvalue()).decode()


async def infer(model: str, inp: dict, retry: bool = True) -> dict:
    """POST /api/v1/inference; one retry on 429/502/503/504 (busy) unless retry is off."""
    for attempt in (1, 2):
        r = await http.post("/api/v1/inference", json={"model": {"alias": model}, "input": inp})
        if r.status_code in (429, 502, 503, 504) and retry and attempt == 1:
            await asyncio.sleep(1.5)
            continue
        r.raise_for_status()
        body = r.json()
        return body.get("output", body)
    raise AssertionError("unreachable")


async def transcribe(pcm: bytes, retry: bool = True) -> str:
    async with stt_slots:
        out = await infer(SPEECH_MODEL, {"audio": wav_uri(pcm), "return_timestamps": False}, retry)
    return (out.get("text") or "").strip()


async def embed(clips: list[bytes]) -> np.ndarray:
    """One voice embedding per clip, in one call: the clips go as one piece of audio with each clip's span."""
    spans, at = [], 0.0
    for c in clips:
        ms = len(c) / 2 / RATE * 1000
        spans.append({"start_ms": round(at), "end_ms": round(at + ms)})
        at += ms
    out = await infer(EMBEDDING_MODEL, {"audio": wav_uri(b"".join(clips)), "segments_json": json.dumps(spans)})
    v = np.asarray(out["embeddings_flat"], float).reshape(int(out["n_embeddings"]), -1)
    return v / np.linalg.norm(v, axis=1, keepdims=True)


def cluster(vecs: np.ndarray, threshold: float) -> list[int]:
    """Average-linkage clustering of unit vectors: merge the two groups with the highest mean pairwise cosine while it
    is >= threshold. Unlike assigning lines one at a time, the result does not depend on their order. A group id per
    vector."""
    sim = (vecs @ vecs.T).astype(float)
    np.fill_diagonal(sim, -np.inf)
    size, group = np.ones(len(vecs)), list(range(len(vecs)))
    while len(vecs) > 1:
        i, j = (int(x) for x in np.unravel_index(int(np.argmax(sim)), sim.shape))
        if sim[i, j] < threshold:
            break
        sim[i] = sim[:, i] = (size[i] * sim[i] + size[j] * sim[j]) / (size[i] + size[j])
        sim[i, i] = -np.inf
        sim[j] = sim[:, j] = -np.inf
        size[i] += size[j]
        group = [i if g == j else g for g in group]
    return group


def dbfs(frame: bytes) -> float:
    s = array("h", frame)
    return 10 * math.log10(sum(x * x for x in s) / max(1, len(s)) / 32768**2 + 1e-12)


class Session:
    def __init__(self, ws: WebSocket):
        self.ws, self.vad = ws, webrtcvad.Vad(2)
        self.pending, self.frames_seen = b"", 0
        self.window: deque[tuple[bytes, bool]] = deque(maxlen=10)   # 300 ms before an utterance starts
        self.utt: list[tuple[bytes, bool]] = []
        self.utt_start, self.silent = 0, 0
        self.lines: list[dict] = []
        self.tasks: set[asyncio.Task] = set()
        self.partial_task: asyncio.Task | None = None
        self.partial_at = 0.0

    async def send(self, msg: dict) -> None:
        try:
            await self.ws.send_text(json.dumps(msg))
        except Exception:
            pass  # the client left; the work goes on so the log is complete

    def feed(self, pcm: bytes) -> None:
        data = self.pending + pcm
        whole = len(data) - len(data) % FRAME
        self.pending = data[whole:]
        for i in range(0, whole, FRAME):
            self.step(data[i:i + FRAME])
        self.maybe_partial()

    def step(self, frame: bytes) -> None:
        voiced = dbfs(frame) >= MIN_DBFS and self.vad.is_speech(frame, RATE)
        self.frames_seen += 1
        if not self.utt:
            self.window.append((frame, voiced))
            if sum(v for _, v in self.window) >= 6:  # most of the last 300 ms is speech: an utterance starts
                self.utt, self.utt_start, self.silent = list(self.window), self.frames_seen - len(self.window), 0
                self.window.clear()
            return
        self.utt.append((frame, voiced))
        self.silent = 0 if voiced else self.silent + 1
        if self.silent >= PAUSE_FRAMES or len(self.utt) >= MAX_FRAMES:
            self.close_utterance()

    def close_utterance(self) -> None:
        frames, start = self.utt, self.utt_start
        keep = len(frames) - max(0, self.silent - 5)            # keep 150 ms of the pause
        self.utt, self.silent, self.partial_at = [], 0, 0.0
        if sum(v for _, v in frames) < MIN_SPEECH_FRAMES:
            return
        pcm = b"".join(f for f, _ in frames[:keep])
        line = {"id": len(self.lines) + 1, "t0": round(start * 0.03, 2), "t1": round((start + keep) * 0.03, 2)}
        self.lines.append(line)
        task = asyncio.create_task(self.finish_line(line, pcm))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def finish_line(self, line: dict, pcm: bytes) -> None:
        try:
            line["text"] = await transcribe(pcm)
        except Exception as e:  # a line that failed is reported, not dropped silently
            line["text"], line["error"] = "", str(e)[:200]
            log(event="stt_failed", id=line["id"], error=line["error"])
        mid, half = len(pcm) // 4 * 2, int(EMBED_CLIP_S * RATE)  # in bytes (2 per sample): +-1.5 s around the middle
        line["clip"] = pcm[max(0, mid - half):mid + half] if len(pcm) >= EMBED_MIN_S * RATE * 2 else b""
        await self.send({"type": "line", **{k: v for k, v in line.items() if k != "clip"}})
        log(event="line", id=line["id"], t0=line["t0"], t1=line["t1"], chars=len(line["text"]))

    def maybe_partial(self) -> None:
        held = len(self.utt) * 0.03
        busy = self.partial_task and not self.partial_task.done()
        if self.utt and held >= self.partial_at + PARTIAL_EVERY_S and not busy:
            self.partial_at = held
            pcm, u = b"".join(f for f, _ in self.utt), round(self.utt_start * 0.03, 2)
            self.partial_task = asyncio.create_task(self.partial(pcm, u))

    async def partial(self, pcm: bytes, u: float) -> None:
        try:
            text = await transcribe(pcm, retry=False)   # interim text: if the gateway is busy, the next one will do
        except Exception:
            return
        if text and self.utt and round(self.utt_start * 0.03, 2) == u:   # still the open utterance
            await self.send({"type": "partial", "u": u, "text": text})

    async def finish(self) -> dict:
        if self.utt:
            self.close_utterance()
        await asyncio.gather(*list(self.tasks))
        await self.send({"type": "finishing"})
        started = time.monotonic()
        await self.speakers()
        lines = sorted((ln for ln in self.lines if ln.get("text")), key=lambda ln: ln["t0"])
        talk: dict[str, float] = {}
        for ln in lines:
            if ln.get("speaker"):
                talk[ln["speaker"]] = talk.get(ln["speaker"], 0) + ln["t1"] - ln["t0"]
        result = {"type": "result", "duration": round(self.frames_seen * 0.03, 2),
                  "speakers": [{"label": k, "talk_time": round(v, 1)} for k, v in sorted(talk.items())],
                  "segments": [{k: ln.get(k) for k in ("id", "t0", "t1", "speaker", "text")} for ln in lines]}
        log(event="result", lines=len(lines), speakers=len(talk), final_pass_s=round(time.monotonic() - started, 2))
        return result

    @staticmethod
    async def embed_batch(lines: list[dict]) -> np.ndarray:
        async with embed_slots:
            return await embed([ln["clip"] for ln in lines])

    async def speakers(self) -> None:
        """Label lines S1, S2, ... by voice: line embeddings grouped by cosine similarity (cluster)."""
        voiced = [ln for ln in self.lines if ln.get("clip")]
        if not voiced:
            return
        try:
            batches = [voiced[i:i + EMBED_BATCH] for i in range(0, len(voiced), EMBED_BATCH)]
            vecs = np.vstack(await asyncio.gather(*(self.embed_batch(b) for b in batches)))
        except Exception as e:
            log(event="speakers_failed", error=str(e)[:200])
            return
        group = cluster(vecs, SAME_SPEAKER)
        names: dict[int, str] = {}
        for ln, g in sorted(zip(voiced, group), key=lambda p: p[0]["t0"]):
            ln["speaker"] = names.setdefault(g, f"S{len(names) + 1}")   # numbered by who speaks first


@app.get("/health")
async def health() -> PlainTextResponse:
    return PlainTextResponse("ok")


@app.get("/")
async def page() -> HTMLResponse:
    return HTMLResponse(PAGE.read_text())


@app.websocket("/ws")
async def ws_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    s = Session(ws)
    log(event="session_start")
    try:
        while True:
            msg = await ws.receive()
            if msg["type"] == "websocket.disconnect":
                break
            if msg.get("bytes"):
                s.feed(msg["bytes"])
            elif msg.get("text") and json.loads(msg["text"]).get("type") == "end":
                await s.send(await s.finish())
                break
    except WebSocketDisconnect:
        pass
    log(event="session_end", lines=len(s.lines))


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8080")), log_level="warning")
