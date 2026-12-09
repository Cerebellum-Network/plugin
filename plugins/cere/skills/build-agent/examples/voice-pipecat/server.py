"""Live voice agent: WebSocket in (PCM16 16 kHz mono), JSON out ({transcript, reply}).

Pipecat 1.18 pipeline: FastAPI WebSocket transport -> Silero VAD (in the user aggregator) -> OpenAI-style
segmented STT (Cere parakeet) -> LLM (Cere glm) -> JSON text frames back. No TTS: Cere serves none.

GET / serves index.html, a browser client (microphone in, transcript and reply out).

Wire protocol on ws://HOST:PORT/ws
  client -> server   binary: raw PCM16 little-endian mono 16 kHz, any chunk size (100 ms is typical)
                     text:   {"type": "end"}   flush now: the server pads 1.2 s of silence so VAD closes the turn
  server -> client   {"type": "transcript", "text": "..."}                 when the user's turn ends
                     {"type": "reply", "transcript": "...", "reply": "..."}  when the LLM is done
"""

import json
import os
from pathlib import Path

import uvicorn
from fastapi import FastAPI, WebSocket
from fastapi.responses import FileResponse
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    Frame,
    InputAudioRawFrame,
    OutputTransportMessageFrame,
    OutputTransportMessageUrgentFrame,
)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.serializers.base_serializer import FrameSerializer
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transcriptions.language import Language
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport
from pipecat.turns.user_stop import SpeechTimeoutUserTurnStopStrategy
from pipecat.turns.user_turn_strategies import UserTurnStrategies
from pipecat.workers.runner import WorkerRunner

PORT = int(os.environ.get("PORT", "8765"))
BASE_URL = os.environ["OPENAI_BASE_URL"]  # set by the driver: https://inference-gateway.<domain>/openai/v1
API_KEY = os.environ.get("OPENAI_API_KEY", "placeholder")  # the egress proxy injects the real key
LLM_MODEL = os.environ.get("MODEL", "glm-5.3-flash")
STT_MODEL = os.environ.get("STT_MODEL", "parakeet-tdt-0.6b-v3")
RATE = 16000
SYSTEM = "You are a voice assistant. Answer in one or two short spoken-style sentences, no markdown."


class JsonSerializer(FrameSerializer):
    """Binary PCM16 in, JSON text out. Only OutputTransportMessageFrame goes back to the client."""

    async def deserialize(self, data):
        if isinstance(data, bytes):
            return InputAudioRawFrame(audio=data, sample_rate=RATE, num_channels=1)
        try:
            msg = json.loads(data)
        except ValueError:
            return None
        if msg.get("type") == "end":  # silence makes VAD stop; the turn then closes by itself
            return InputAudioRawFrame(audio=b"\x00\x00" * int(RATE * 1.2), sample_rate=RATE, num_channels=1)
        return None

    async def serialize(self, frame: Frame):
        if self.should_ignore_frame(frame):  # drops the RTVI protocol chatter the task emits by default
            return None
        if isinstance(frame, (OutputTransportMessageFrame, OutputTransportMessageUrgentFrame)):
            return json.dumps(frame.message)
        return None


app = FastAPI()


@app.get("/health")
async def health():
    return {"ok": True}


@app.get("/")
async def page():
    """The browser client: open https://8765-<sandbox id>.sbx.<domain>/?sbx_token=... and talk."""
    return FileResponse(Path(__file__).with_name("index.html"))


@app.websocket("/ws")
async def ws(websocket: WebSocket):
    await websocket.accept()
    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True, audio_in_sample_rate=RATE, audio_out_enabled=False,
            serializer=JsonSerializer(), allowed_origins=[],  # allow any Origin; the sandbox ingress token is the auth
        ),
    )
    stt = OpenAISTTService(
        api_key=API_KEY, base_url=BASE_URL,
        settings=OpenAISTTService.Settings(model=STT_MODEL, language=Language.EN),
    )
    llm = OpenAILLMService(
        api_key=API_KEY, base_url=BASE_URL,
        settings=OpenAILLMService.Settings(model=LLM_MODEL, system_instruction=SYSTEM,
                                           max_completion_tokens=2048),  # reasoning model: small budgets give empty content
    )
    context = LLMContext()
    user_agg, assistant_agg = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.6)),
            user_turn_strategies=UserTurnStrategies(stop=[SpeechTimeoutUserTurnStopStrategy()]),
        ),
    )
    task = PipelineTask(
        Pipeline([transport.input(), stt, user_agg, llm, assistant_agg, transport.output()]),
        params=PipelineParams(audio_in_sample_rate=RATE),
    )
    last = {"transcript": ""}

    @user_agg.event_handler("on_user_turn_stopped")
    async def on_user(aggregator, strategy, message):
        last["transcript"] = message.content or ""
        # urgent = system frame: reaches the client now instead of queueing behind the LLM call
        await task.queue_frame(OutputTransportMessageUrgentFrame(message={"type": "transcript", "text": last["transcript"]}))

    @assistant_agg.event_handler("on_assistant_turn_stopped")
    async def on_bot(aggregator, message):
        await task.queue_frame(OutputTransportMessageFrame(
            message={"type": "reply", "transcript": last["transcript"], "reply": message.content}))

    @transport.event_handler("on_client_disconnected")
    async def on_disc(transport, websocket):
        await task.cancel()

    runner = WorkerRunner(handle_sigint=False)
    await runner.add_workers(task)
    await runner.run()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
