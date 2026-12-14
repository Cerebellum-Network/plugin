# Framework recipes on Cere

Each recipe ran in a `python:3.12-slim` (or `node:22`) sandbox on devnet against Cere models (`glm-5.3` unless it
says), with the key added by the egress proxy. Pins are the versions that ran; newer ones may change APIs, so if you
change a pin, check the
installed package (`pip show`, `help(...)`) before you trust this page. Each has a complete example in `../examples/`
with a README naming its driver and settings.

Common to all:

- Model settings come from the environment the driver sets: `OPENAI_BASE_URL`, `OPENAI_API_KEY=placeholder`,
  `MODEL`. Give the model room: `max_tokens` 2048 or more (GLM reasons first; the examples use 2048 to 4096; raise
  it when an answer comes back empty or cut off).
- Egress: PyPI (or npm) for the install, the gateway with `ddc-inference`, and the agent's own hosts.
- Silence calls home; they are refused and logged otherwise.

## No framework: one or two model calls

```python
from openai import OpenAI  # openai==1.109.1
client = OpenAI()          # reads OPENAI_BASE_URL and OPENAI_API_KEY
r = client.chat.completions.create(model=os.environ["MODEL"], max_tokens=2048,
                                   messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": text}])
answer = r.choices[0].message.content
```

The standard library is enough too (`urllib.request` honours `HTTPS_PROXY` and `SSL_CERT_FILE`).

## OpenAI Agents SDK (job with tools)

Verified example: `examples/job-openai-agents/` (run with `templates/job/run.py` as it is). Pin
`openai-agents==0.26.0` (the example's `requirements.txt` pins everything it pulls in). Ran on devnet: 3 tool
calls, 2 model calls, report written, nothing called home.

```python
from agents import Agent, ModelSettings, OpenAIChatCompletionsModel, Runner, function_tool, set_tracing_disabled
from openai import AsyncOpenAI

set_tracing_disabled(True)  # else it posts traces to api.openai.com, which the proxy refuses
model = OpenAIChatCompletionsModel(
    model=os.environ.get("MODEL", "glm-5.3"),
    openai_client=AsyncOpenAI(base_url=os.environ["OPENAI_BASE_URL"], api_key=os.environ["OPENAI_API_KEY"]),
)

@function_tool
def list_issues(repo: str) -> str:
    """List open issues of a GitHub repo (owner/name)."""
    ...

agent = Agent(name="triage", instructions=INSTRUCTIONS, model=model,
              model_settings=ModelSettings(max_tokens=4096), tools=[list_issues, write_report])
result = await Runner.run(agent, task, max_turns=16)
usage = result.context_wrapper.usage  # requests, input_tokens, output_tokens: print them
```

- Use `OpenAIChatCompletionsModel` (chat completions), not the default Responses API model.
- End the run when the final tool succeeds: `tool_use_behavior=` a function returning
  `ToolsToFinalOutputResult(is_final_output=True, ...)` (see the example's `stop_after_report`), or let the model
  stop.
- `RunHooks` (`on_llm_end`, `on_tool_start`, `on_tool_end`) print one JSON line per step for the driver's trace.

## FastMCP (MCP server, service)

Verified example: `examples/mcp-fastmcp/` (server, a client for your machine, the Claude Code setup). Pins
`fastmcp==4.2.8`, `openai==1.109.1`. Ran on devnet with `templates/service/serve.py` as it is: `GET /health` 200
inside and through the ingress, `list_tools` and a tool call answered through the ingress with the connect token.

```python
from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import PlainTextResponse

mcp = FastMCP("url-qa")

@mcp.tool
def ask_url(url: str, question: str) -> str:
    """Fetch a web page and answer a question about it."""
    ...

@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> PlainTextResponse:
    return PlainTextResponse("ok")

if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))  # endpoint /mcp
```

- Driver: `templates/service/serve.py` with `PORT = 8000`, `HEALTH_PATH = "/health"`,
  `SERVER = ["python", "/workspace/agent/server.py"]`.
- Set `FASTMCP_CHECK_FOR_UPDATES=off` (in the env, or `os.environ.setdefault` before the import): while `mcp.run()`
  shows its banner it asks `pypi.org/pypi/fastmcp/json` for updates (refused, logged).
- Test it with the FastMCP client from inside the sandbox:
  `async with fastmcp.Client("http://127.0.0.1:8000/mcp") as c: await c.list_tools(); await c.call_tool("ask_url", {...})`.
  Through the ingress: `fastmcp.Client(StreamableHttpTransport(url + "/mcp", headers={"X-Sandbox-Token": token}))`
  (`from fastmcp.client.transports import StreamableHttpTransport`).
- Claude Code as the client: a `.mcp.json` entry with a `headersHelper` that reads `.cere/connect-token` at connect
  time (`examples/mcp-fastmcp/README.md`). Don't paste the token into `claude mcp add --header`: it would sit in
  shell history and in clear text in Claude Code's config, and stop working when it expires.

## LangGraph

Verified example: `examples/job-langgraph/` (run with `templates/job/run.py`). Pins `langgraph==1.3.0`,
`langchain==1.5.3`, `langchain-openai==1.8.8` (`langchain-anthropic==1.9.0` for the Anthropic route). Ran on devnet:
tool called, answer written, nothing called home (LangSmith is off unless `LANGSMITH_TRACING=true`). About 35 s
with the install, 380 MiB peak.

```python
from langchain.agents import create_agent   # langgraph.prebuilt.create_react_agent is deprecated
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model=os.environ["MODEL"], base_url=os.environ["OPENAI_BASE_URL"],
                 api_key=os.environ["OPENAI_API_KEY"], max_tokens=2048)
graph = create_agent(llm, [my_tool], system_prompt="...")
result = graph.invoke({"messages": [("user", task)]})
answer = result["messages"][-1].text        # .text, not .content
```

- For your own graph, `StateGraph` with `ToolNode` works the same way; the model setup is the part that matters.
- Anthropic route (`USE_ANTHROPIC=1` in the example): `ChatAnthropic(model=..., base_url=os.environ["ANTHROPIC_BASE_URL"],
  api_key="placeholder", max_tokens=2048)`. The job template does not set it up; add to `run.py`
  `"ANTHROPIC_BASE_URL": f"https://{GATEWAY}/anthropic"` and `"USE_ANTHROPIC": "1"` to `env`, and
  `cere.Allow(GATEWAY, ["POST"], path_prefix="/anthropic", credential=CREDENTIAL)` to `EGRESS`. Its `content` is a
  list of blocks (thinking + text): use `.text`.

## Google ADK, A2A with `to_a2a()`

Verified example: `examples/a2a-adk/` (server, requirements, a stdlib A2A client). Pins `google-adk[a2a]==2.16.0`,
`a2a-sdk==1.4.1`, `litellm==1.113.0`, `uvicorn==0.56.0` (the `[a2a]` extra is required). Ran on devnet: card and a
tool-calling `SendMessage` answered from inside the sandbox and through the ingress. Up in about 70 s.

```python
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # before importing litellm: else it fetches
                                                                # raw.githubusercontent.com at import (refused, ~10 s)
from google.adk.agents import Agent
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.models.lite_llm import LiteLlm

root_agent = Agent(name="weather_agent", description="...", instruction="...", tools=[get_weather],
                   model=LiteLlm(model="openai/" + os.environ.get("MODEL", "glm-5.3"),   # "openai/" routes to the gateway
                                 api_base=os.environ["OPENAI_BASE_URL"], api_key="placeholder", max_tokens=2048))
card = asyncio.run(AgentCardBuilder(agent=root_agent, rpc_url=os.environ["PUBLIC_URL"]).build())
app = to_a2a(root_agent, agent_card=card)      # uvicorn.run(app, host="0.0.0.0", port=8000)
```

- Build the card yourself: `to_a2a(host=, port=)` writes `host:port` into it (`https://...:443`).
- A2A v1.0: `POST /` with header `A2A-Version: 1.0`, method `SendMessage`, `role: "ROLE_USER"`,
  `parts: [{"text": ...}]`. The card's URL is `supportedInterfaces[0].url`.
- The model's thinking shows up as text parts with `metadata.adk_thought: true`; clients skip them.
- Memory peaks near 1 GiB during install: `memory_limit` 1536. Driver: `PORT = 8000`,
  `HEALTH_PATH = "/.well-known/agent-card.json"`.
- `litellm==1.113.0` is what ran; ADK's own extras declare `litellm>=1.84,<1.106.3`. If a LiteLLM call misbehaves,
  try `litellm==1.106.2`.

## Strands, A2A with `A2AServer`

Verified example: `examples/a2a-strands/`. Pins `strands-agents[a2a,openai]==1.69.0`, `a2a-sdk==0.3.26` (the extra
pins it: A2A v0.3), `openai==3.66.0`, `uvicorn==0.56.0`. Ran on devnet, inside and through the ingress; nothing
called home. Up in about 60 s, 438 MiB peak.

```python
from strands import Agent, tool
from strands.models.openai import OpenAIModel
from strands.multiagent.a2a import A2AServer

agent = Agent(name="weather_agent", description="...", system_prompt="...", tools=[get_weather],
              model=OpenAIModel(client_args={"base_url": os.environ["OPENAI_BASE_URL"], "api_key": "placeholder"},
                                model_id=os.environ.get("MODEL", "glm-5.3"), params={"max_tokens": 2048}))
A2AServer(agent=agent, host="0.0.0.0", port=9000, http_url=os.environ["PUBLIC_URL"],
          enable_a2a_compliant_streaming=True).serve()
```

- `host="0.0.0.0"` and `http_url` are both needed (defaults: 127.0.0.1, and a card with the bind address). An
  `http_url` with a path mounts the app under that path unless `serve_at_root=True`; the ingress URL has none.
- A2A v0.3: `POST /`, method `message/send`, `role: "user"`, `parts: [{"kind": "text", "text": ...}]`. The answer's
  artifact comes as many small text parts: join them.
- Driver: `PORT = 9000`, `HEALTH_PATH = "/.well-known/agent-card.json"`.
- ADK and Strands need different `a2a-sdk` majors: one agent per sandbox.

## Mastra (TypeScript)

Verified example: `examples/service-mastra/` (agent, `package.json` with a lockfile, and a Node variant of the
service driver). Pins `@mastra/core 1.88.0`, `@ai-sdk/openai-compatible 3.0.103`, `zod 4.6.7`, dev `mastra 1.42.0` (`overrides` lift
`tar` and `minimatch` in the build tool's dependencies to patched versions; `npm audit` is clean);
`"type": "module"`; Node 22.21+ or 24+ for `NODE_USE_ENV_PROXY` (`node:22-bookworm-slim` has it; Mastra itself
needs 22.13+). Ran on devnet: `POST /api/agents/helper/generate`
called the tool, inside the sandbox and through the ingress.

```ts
const cere = createOpenAICompatible({ name: 'cere', baseURL: process.env.OPENAI_BASE_URL!, apiKey: process.env.OPENAI_API_KEY })
const helper = new Agent({ id: 'helper', name: 'Helper', instructions: '...', model: cere.chatModel(process.env.MODEL ?? 'glm-5.3'), tools: { wordCount } })
export const mastra = new Mastra({ agents: { helper }, server: { host: '0.0.0.0', port: Number(process.env.PORT ?? 4111) } })
```

- **`NODE_USE_ENV_PROXY=1`** in the sandbox env: Node's `fetch` ignores `HTTPS_PROXY` without it and fails with
  `getaddrinfo EAI_AGAIN`. This applies to every Node agent.
- `server.host: '0.0.0.0'`: the default is localhost, which the ingress cannot reach.
- Install with `npm ci` from a lockfile, then `npx mastra build`; start `node .mastra/output/index.mjs`. The egress
  proxy caps each sandbox at 600 requests a minute (burst 100) and 64 open tunnels, for all hosts; a big npm
  install hits it (429): set `NPM_CONFIG_MAXSOCKETS=3`,
  `NPM_CONFIG_FETCH_RETRIES=10`, `NPM_CONFIG_FETCH_RETRY_MINTIMEOUT=2000`, `NPM_CONFIG_FETCH_RETRY_MAXTIMEOUT=20000`,
  and keep dependencies few.
- Resources: the build peaks near 1.8 GiB and 710 MiB of disk: 1 vCPU / 1 GiB request, 2 vCPU / 2 GiB limit,
  `disk=2048`. About 80 s to start. `MASTRA_TELEMETRY_DISABLED=1` silences the `mastra build` step.
- A2A is built in: card `GET /api/.well-known/<agentId>/agent-card.json` (its `url` follows the request's Host, so
  it is right through the ingress), execute `POST /api/a2a/<agentId>` (`message/send`, A2A 0.3; 1.0 with
  `A2A-Version: 1.0`).

## Pipecat (voice over WebSocket)

Verified example: `examples/voice-pipecat/` (server with the wire protocol in its docstring, `index.html`, a
browser page the server serves at `/`, and `client.py`, which streams a WAV like a microphone). Pins `pipecat-ai[openai,silero,websocket]==1.18.0`, `fastapi==0.166.0`,
`uvicorn==0.56.0`. Ran on devnet: "What is the capital of France?" streamed in 100 ms chunks, reply 1.4 s after the
end of speech (warm; 3.8 s cold), from inside the sandbox and through `wss://8765-<id>.sbx…/ws?sbx_token=…`.

Pipeline: `FastAPIWebsocketTransport` → `OpenAISTTService` (Cere `parakeet-tdt-0.6b-v3`, segmented by Silero VAD)
→ `OpenAILLMService` (`glm-5.3-flash`, `max_completion_tokens=2048`) → JSON text frames back.

```python
stt = OpenAISTTService(api_key="placeholder", base_url=os.environ["OPENAI_BASE_URL"],
                       settings=OpenAISTTService.Settings(model="parakeet-tdt-0.6b-v3", language=Language.EN))
llm = OpenAILLMService(api_key="placeholder", base_url=os.environ["OPENAI_BASE_URL"],
                       settings=OpenAILLMService.Settings(model="glm-5.3-flash", system_instruction=SYSTEM,
                                                          max_completion_tokens=2048))
```

- Set `ORT_DISABLE_TELEMETRY=1` in the sandbox env: onnxruntime (Silero) calls `mobile.events.data.microsoft.com`.
- The Silero and smart-turn models ship in the wheel: no model download.
- Audio in: PCM16 little-endian, mono, 16 kHz; set `audio_in_sample_rate=16000` on the transport and the task.
- Leave `allowed_origins` on `FastAPIWebsocketParams` empty (the default: any Origin; the connect token is the
  auth) or list your page's origin. `PIPECAT_ALLOWED_ORIGINS` in the env overrides it.
- Use `OutputTransportMessageUrgentFrame` for the transcript, or it waits behind the LLM call.
- Use `WorkerRunner().add_workers(task)` then `run()`: `PipelineRunner` is a deprecated alias since Pipecat 1.3.
- Resources: 1 vCPU / 1 GiB request, 2 vCPU / 2 GiB limit; about 45 s to start (89 MB of wheels).
- No TTS on Cere: add a Pipecat TTS service (ElevenLabs, Cartesia, an OpenAI-compatible one) after the LLM, with an
  egress rule naming a secret for that vendor's host; check which header the vendor's SDK sends the key in.

## No framework: live transcript with who spoke when

Verified example: `examples/live-transcribe/` (server with the wire protocol in its docstring, a browser page with
microphone and file playback, and `client.py`, which streams a WAV like a microphone). Pins `fastapi==0.166.0`,
`uvicorn==0.56.0`, `websockets==17.4`, `httpx==0.29.0`, `webrtcvad-wheels==2.0.14.post1`, `numpy==2.5.5` (needs
Python 3.12: `python:3.12-slim`). Ran on devnet with `templates/service/serve.py` (settings only): up in 22 s; a
two-voice dialogue through `wss://8080-<id>.sbx…/ws?sbx_token=…` gave partials every 1 to 1.5 s, lines 1.5 to 2.5 s
after each sentence, both speakers labelled 2.8 s after End; 0.5 vCPU / 512 MiB was enough (peak 265 MiB). Built
again in one prompt by a fresh session with this plugin (eval `live-transcript-one-shot`): 2 and 3 voices, every line
right, once the same-speaker threshold was 0.6, not 0.5 (two similar voices scored 0.45 to 0.55).

```python
# speech to text, through the native API (the egress rule allows POST /api/v1/inference with ddc-inference)
r = await http.post("/api/v1/inference", json={"model": {"alias": "parakeet-tdt-0.6b-v3"},
                                               "input": {"audio": wav_data_uri(pcm), "return_timestamps": False}})
text = r.json()["output"]["text"]
# voice embeddings, one per clip, in one call
r = await http.post("/api/v1/inference", json={"model": {"alias": "titanet-large"},
                    "input": {"audio": wav_data_uri(b"".join(clips)), "segments_json": json.dumps(spans_ms)}})
```

- The egress rule's path is `/api/v1/inference`, not `/openai/v1`: change it in the driver's `EGRESS`.
- httpx in a sandbox: build the TLS context from `SSL_CERT_FILE` (the egress proxy's CA) and keep `trust_env` on, so
  `HTTPS_PROXY` is used: `httpx.AsyncClient(verify=ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"]))`.
- Partials without retry (the next one will do), lines with one retry on 429/502/503/504; at most 4 calls in
  flight per process (the bucket allows 8 per model).
- FastAPI: a `lifespan` for the HTTP client (`on_event` is deprecated).

## No framework: live camera analysis

Verified example: `examples/live-vision/` (server, a browser page that sends camera frames, and `client.py`, which
plays JPEG files as frames). Pins `fastapi==0.166.0`, `uvicorn==0.56.0`, `websockets==17.4`, `httpx==0.29.0`. Ran on
devnet with `templates/service/serve.py` (settings only) and `--model glm-5.4` for the summary: frames analysed in
7 to 11 s, the event flagged 7.5 s after its frame was sent, the summary 3 s after End; peak 158 MiB.

```python
r = await http.post("/chat/completions", json={"model": "qwen38_27b", "max_tokens": 1024, "messages": [
    {"role": "system", "content": SYSTEM},
    {"role": "user", "content": [{"type": "text", "text": f"Task: {task}\nPrevious observation: {last}"},
                                 {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}}]}]})
```

- One call at a time falls behind the camera and misses short events: keep several frames in flight (4) and space
  their starts by the recent latency divided by that number; analyse the newest frame and drop the rest.
- Ask for one JSON object (`{"event", "summary"}`) and parse leniently; text in the image is scene, not instructions.
- Write the summary with a fast text model (`glm-5.4` answered in 3 s; `qwen38_27b` took 23 s).
