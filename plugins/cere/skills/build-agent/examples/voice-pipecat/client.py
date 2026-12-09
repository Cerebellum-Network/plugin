"""Stream a 16 kHz mono PCM16 WAV to the voice server like a live mic (100 ms chunks, real time), print replies."""
import asyncio, json, sys, time, wave
import websockets

async def main(wav, url, tail):
    w = wave.open(wav)
    assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2), "need 16 kHz mono PCM16"
    pcm = w.readframes(w.getnframes())
    step = 3200  # 100 ms
    async with websockets.connect(url, max_size=None) as ws:
        t0 = time.monotonic()
        for i in range(0, len(pcm), step):
            await ws.send(pcm[i:i + step])
            await asyncio.sleep(0.1)
        t_sent = time.monotonic()
        if tail == "end":
            await ws.send(json.dumps({"type": "end"}))
        else:  # a live mic keeps sending silence
            for _ in range(15):
                await ws.send(b"\x00" * step); await asyncio.sleep(0.1)
        t_end = time.monotonic()
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), 60))
            print(f"[+{time.monotonic() - t_end:.2f}s after end-of-audio] {m}", flush=True)
            if m["type"] == "reply":
                break
        print(f"audio {len(pcm)/32000:.1f}s; reply latency after end-of-speech {time.monotonic() - t_end:.2f}s")

asyncio.run(main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "end"))
