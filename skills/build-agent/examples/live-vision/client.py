"""Play still images into the live camera agent as a camera would, and print what it reports.

    python client.py "Tell me when a red circle appears" frames/*.jpg \
        --url "wss://8080-<sandbox id>.sbx.<domain>/ws?sbx_token=$(cat .cere/connect-token)"
    python client.py "..." frames/*.jpg --url ws://127.0.0.1:8080/ws    # a server on this machine

Each image is sent as one JPEG frame, one per --every seconds (default 1), in the order given; frames of a video:
ffmpeg -i clip.mp4 -vf fps=1,scale=640:-1 frames/%04d.jpg. Ends with {"type": "end"} and prints the summary.
Needs: pip install websockets==17.4
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time

import websockets


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("images", nargs="+")
    ap.add_argument("--url", required=True)
    ap.add_argument("--every", type=float, default=1.0)
    ap.add_argument("--hold", type=float, default=8.0, help="seconds to keep the last frame on before ending")
    a = ap.parse_args()
    t0 = time.monotonic()
    async with websockets.connect(a.url, max_size=None) as ws:
        await ws.send(json.dumps({"type": "task", "text": a.task}))

        async def send() -> None:
            for path in a.images:
                await ws.send(open(path, "rb").read())
                await asyncio.sleep(a.every)
            await asyncio.sleep(a.hold)
            await ws.send(json.dumps({"type": "end"}))

        sender = asyncio.create_task(send())
        async for raw in ws:
            m = json.loads(raw)
            at = f"{time.monotonic() - t0:6.1f}s"
            if m["type"] == "observation":
                flag = "EVENT" if m["event"] else "     "
                print(at, flag, f"frame {m['frame']} ({m['seconds']}s):", m["summary"])
            elif m["type"] == "error":
                print(at, "error", m["message"])
            elif m["type"] == "result":
                print(at, "result", f"{m['frames_analysed']} of {m['frames_in']} frames analysed,",
                      f"{len(m['events'])} events:", m["summary"])
                break
        await sender


if __name__ == "__main__":
    asyncio.run(main())
