"""Stream a WAV into the live transcriber as a microphone would, and print what comes back.

    python client.py meeting.wav "wss://8080-<sandbox id>.sbx.<domain>/ws?sbx_token=$(cat .cere/connect-token)"
    python client.py meeting.wav ws://127.0.0.1:8080/ws          # a server on this machine

The WAV must be 16 kHz, 16-bit, mono (ffmpeg -i in.m4a -ar 16000 -ac 1 meeting.wav). It is sent in 100 ms chunks at
real-time pace (--fast: as fast as the socket takes it). Prints partials, lines, and the result as JSON at the end.
Needs: pip install websockets==17.4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
import wave

import websockets


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("url")
    ap.add_argument("--fast", action="store_true")
    ap.add_argument("--out", default="", help="write the result JSON here")
    a = ap.parse_args()
    with wave.open(a.wav) as w:
        if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (16000, 2, 1):
            raise SystemExit("need a 16 kHz 16-bit mono WAV: ffmpeg -i in -ar 16000 -ac 1 out.wav")
        pcm = w.readframes(w.getnframes())
    t0 = time.monotonic()
    async with websockets.connect(a.url, max_size=None) as ws:

        async def send() -> None:
            for i in range(0, len(pcm), 3200):  # 100 ms
                await ws.send(pcm[i:i + 3200])
                if not a.fast:
                    await asyncio.sleep(max(0.0, t0 + (i + 3200) / 32000 - time.monotonic()))
            await ws.send(json.dumps({"type": "end"}))

        sender = asyncio.create_task(send())
        async for raw in ws:
            m = json.loads(raw)
            at = f"{time.monotonic() - t0:6.1f}s"
            if m["type"] == "partial":
                print(at, "partial", m["text"])
            elif m["type"] == "line":
                print(at, "LINE   ", f"[{m['t0']:.1f}-{m['t1']:.1f}]", m["text"])
            elif m["type"] == "finishing":
                print(at, "finishing: finding the speakers")
            elif m["type"] == "result":
                print(at, "result ", json.dumps({k: m[k] for k in ("duration", "speakers")}))
                for s in m["segments"]:
                    print(f"         {s['speaker'] or '?':>3} [{s['t0']:.1f}-{s['t1']:.1f}] {s['text']}")
                if a.out:
                    open(a.out, "w").write(json.dumps(m, indent=2))
                break
        await sender


if __name__ == "__main__":
    asyncio.run(main())
