# Agent shapes on Cere

Every shape is one sandbox (a gVisor container on a node) created by a driver on the developer's machine. The
sandbox's main process is `sleep infinity`; the driver uploads the code and runs it as an exec. That way the
sandbox outlives a crash of the agent, and the driver can read its files before it terminates it. Hosts below use
`<domain>`: [../../sandboxes/references/network.md](../../sandboxes/references/network.md).

## Job: run to completion

- Driver: `templates/job/run.py`. Create → upload `agent/` (never `.env`, keys or credential files) → `pip install`
  → start the entry point detached and follow its output (reconnects if the connection drops during a long model
  call) → copy `/workspace/out/` → terminate with the result as the reason → print usage and egress.
- Input: argv → `/workspace/input.txt` (or files uploaded next to the agent). Output: files under
  `/workspace/out/`, created with `retain` so they stay readable for 24 h however the sandbox ends
  (`cere sandbox get-file <id> /workspace/out/report.md`).
- Terminate with a reason (`sb.terminate(reason="job succeeded")`): it becomes the sandbox's exit reason
  (`terminated by API: job succeeded`), the platform's record of the outcome.
- Timeouts: the sandbox's `timeout` covers install + run (default 300 s; set it); `idle_timeout` ends a sandbox
  nobody execs in.
- Longer than a few minutes, or the driver may die: start the agent detached
  (`sb.exec(..., detach=True, idempotency_key=f"{task}:{attempt}")`), follow it with `ex.stream()` from byte offsets,
  and learn it ended from `exec.exited` events (`cere events`, `cere.events`) or a webhook. The output is kept on
  the node (last 4 MiB per stream).
- Many jobs at once (fan-out): one sandbox per item, a `run=<id>` label beside `agent=<name>`, `cere limits` caps how
  many are active (20 by default; a create over it is 409 `limit_active_sandboxes`), then
  `cere usage summary --label run=<id>`. Keep each sandbox's model calls under the inference limits
  ([../../inference/SKILL.md](../../inference/SKILL.md)).

### On a schedule ("every morning", "each hour")

Cere has no scheduler. Run the driver from the user's cron, CI or any scheduler they already have:

- In CI, sign in with an access token, not a browser: Developer Console › Access tokens › **A token for CI**
  (1, 7 or 30 days), stored in the CI's secret store, then `cere login --token-stdin < token-file` or
  `CERE_TOKEN` in the job's environment. The token runs sandboxes billed to the bucket: never print it.
- If the job calls Cere's models, `ddc-inference` is the login token stored in the egress proxy and expires with
  it: re-run `cere secret set ddc-inference --from-login` after each new token (the job can do it first).
- Add `schedule=daily` beside `agent=<name>` and read the runs' cost with `cere usage summary --label ...`.
- Say plainly that the schedule lives outside Cere.

### Packaged as an image

When the install is slow (heavy frameworks take 60 to 80 s at every start) or the agent already ships as a
container, run its image instead of installing at start: a public image works as it is, a private one needs a
`registry` secret (`cere secret set NAME --type registry --username U ...`, then `--registry-credential NAME`). The
image must trust the egress proxy's CA (`SSL_CERT_FILE`) and have a `linux/amd64` build. Docs:
`https://docs.<domain>/sandboxes/run-an-agent.md`.

### A ready-made harness (Claude Code or another, no custom code)

When the agent is "Claude Code (or another harness) with this prompt, these tools and these hosts", it is still a job:
an ordinary sandbox whose command runs the harness. This plugin has no tested recipe for a particular harness yet, so
say that, and prove the run like any other.

- `IMAGE` is an image that has the harness; otherwise add an install step to the driver and the package registry to
  `EGRESS`. Put the prompt and the harness's settings in `agent/`.
- `ENTRY` is the harness's own non-interactive command. Take it, and the flags that limit its tools, from its docs or
  `--help`; don't guess. The input is in `/workspace/input.txt`; the result must land under `/workspace/out/` (the
  driver reports a run with nothing there as failed).
- The model: the gateway's OpenAI- or Anthropic-compatible API with a placeholder key and the `ddc-inference` rule
  ([../../inference/SKILL.md](../../inference/SKILL.md), "The key"). Add a rule for each host its tools call.
- Claude Code wants 1 vCPU / 1 GiB and 2 to 3 GiB disk: raise the driver's `cpu` and `memory`, and set `disk`.
- Docs for an agent that is an image's main command: `https://docs.<domain>/sandboxes/run-an-agent.md`.

## Service: a server on a port

- Driver: `templates/service/serve.py up|status|logs|token|down`. Create → upload → install → start the server as a
  **detached exec with `timeout=0`** (an exec's default timeout is 1 h, after which it is reported exited) → wait
  until it answers on `127.0.0.1:PORT` inside the sandbox → set the port's visibility → mint a connect token →
  check through the ingress. `up` refuses while the service it recorded still runs; `down` it first.
- The server must listen on `0.0.0.0`, not `127.0.0.1`.
- URL: `https://<port>-<sandbox id>.sbx.<domain>/<path>`. HTTP and WebSocket only, no raw TCP. The sandbox id is
  known only after create, so the driver passes `PUBLIC_URL` to the server's exec: an A2A card's `url` must be this
  public URL, never `localhost`.
- Who may call it:
  - **private** (the default for every port): the caller sends a connect token, `X-Sandbox-Token: sbxc_...`
    (header), or `?sbx_token=` (query; for a browser or a WebSocket, which cannot set headers; the ingress then
    sets a cookie and strips the parameter). Mint it with `POST /v1/sandboxes/{id}/connect-token`
    `{"port": 8000, "ttl_s": 3600}` (1 s to 24 h). It cannot be revoked before it expires, so keep it short.
    The bucket owner's login or access token in `X-Auth-Token` also works.
  - **public**: no platform credential at all; the app must authenticate callers itself. Use it only when asked.
  - The ingress strips its own credentials and passes `Authorization` untouched, so the app can use
    `Authorization` for its own auth.
- With cere 0.1.18 neither the SDK nor the CLI wraps ports or connect tokens: the template calls the API with
  `cere.default_client().call(...)`. Releases newer than 0.1.18 may add `ports=` to `Sandbox.create` and
  `cere sandbox port`; check `--help`.
- Lifetime: a service bills while it runs. Give it `--minutes`, tell the user, and `down` it when the test is over
  unless they asked to keep it. `timeout=0` (no timeout) only when the user wants it to stay up.
- Clients:
  - MCP (Claude Code): a project `.mcp.json` entry whose `headersHelper` reads `.cere/connect-token` when Claude Code
    connects, so the token is neither in shell history nor in clear text in Claude Code's config:
    `examples/mcp-fastmcp/README.md`. Re-mint with `serve.py token` when it expires.
  - A2A: fetch `<url>/.well-known/agent-card.json` with the header, then JSON-RPC `message/send` (A2A 0.3:
    Strands, Mastra) or `SendMessage` with header `A2A-Version: 1.0` (A2A 1.0: ADK with `a2a-sdk` 1.x). Check
    which the card's `protocolVersion` says.
  - HTTP: `curl -H "X-Sandbox-Token: $(cat .cere/connect-token)" <url>/...`.
- The ingress is live on devnet: HTTP, SSE and WebSocket, connect tokens in the header, `?sbx_token=` and the
  cookie. Always prove a service through it, the way its client will call it. Its answers are in
  [../../sandboxes/references/ports-and-ingress.md](../../sandboxes/references/ports-and-ingress.md); if it fails
  while the in-sandbox check passes, quote its answer, prove the service from inside the sandbox
  (`sb.exec("python", "-c", "<client against http://127.0.0.1:PORT>")`) and report it with the sandbox id.

### Webhook receiver

A service that a third party (GitHub, Stripe, Slack, Cere's own `cere webhook`) calls:

- A short test: keep the port private and register `https://<port>-<id>.sbx.<domain>/hook?sbx_token=<token>` with
  the sender (the ingress strips the token). A connect token lives at most 24 h, so this is for tests only.
- To keep it running: a **public** port, and the app checks the sender's signature on every request (for example
  GitHub's `X-Hub-Signature-256`, Cere's `webhook-signature`) and answers 401 otherwise. The signing secret is the
  one secret a receiver must hold: generate one for this receiver only, register it with the sender, and upload it
  as a file (`sb.write_file("/workspace/.webhook-secret", ...)` from a 0600 file on the developer's machine). It
  verifies requests and grants nothing elsewhere; never reuse an API key for it.
- Answer fast (2xx within a few seconds) and do the work after; senders retry on timeouts. Set `--minutes` (or
  `timeout=0` when asked to keep it up) and say what it costs while it waits; an open connection is not needed.

## Live: WebSocket audio, video or streams

- Same driver and URL as a service, with `wss://`. A browser passes the token as `?sbx_token=`; serve the page from
  the same server so its WebSocket is same-origin and carries the cookie (the `live-*` and `voice-pipecat` examples).
- **A live transcript** (`examples/live-transcribe/`): the browser sends 16 kHz mono PCM16 in 100 ms binary frames
  (an AudioWorklet resamples the microphone); the server cuts utterances at pauses with a voice activity detector
  (`webrtcvad-wheels`), sends a **partial** by transcribing the open utterance again every second, and a **line**
  when it ends. Speech to text on Cere (`parakeet-tdt-0.6b-v3`) is not streaming: this is how live text is made
  from it, a line 1.5 to 2.5 s after the sentence ends. **Who spoke when**: voice embeddings of each line
  (`titanet-large`) clustered by cosine similarity, at End; `pyannote-segmentation-3.0` splits a line where two
  people talk. The transcript is private: log counts, not text.
- **A voice assistant** (`examples/voice-pipecat/`): each utterance to text, then a chat model's reply;
  `glm-5.4` or `glm-5.3-flash` for latency.
- **A camera or video** (`examples/live-vision/`): the browser sends a JPEG frame a second (640 px wide); the server
  has `qwen38_27b` look at the newest frame against the user's task, several frames in flight, and drops the frames
  in between. 5 to 15 s per frame on devnet, so an observation comes every 2 to 4 s about 8 s behind the camera:
  say so when the user asks for "real time". A recorded video is a job instead: frames with ffmpeg, analysed in
  parallel (keep under 8 calls in flight).
- Requests: a 15 s utterance is a 640 KB body and 2.4 MB worked from a sandbox; inference allows 32 MiB and 5 minutes
  per call, so a recording of several minutes is one call.
- Text to speech: Cere serves no TTS model. Return text, or call a vendor's TTS: hosts and headers in
  `external-providers.md`, "Speech out".
- WebSockets out of the sandbox (to a vendor) work through the egress proxy like any request: the rule needs `GET`
  on the host, and the proxy adds the secret's header to the upgrade (checked on devnet, 14 Dec 2026).

## Generate media (images, video, speech)

Cere serves no image, video, speech or music generation model, so the agent calls a vendor: which ones, their hosts
and headers, and how to choose with the user are in `external-providers.md`.

- **The key is a secret**, never in the sandbox or the chat: the user stores it from their own terminal (the
  commands are in `external-providers.md`, "Storing a vendor key"), and the egress rule names it:
  `cere.Allow("<api host>", ["POST", "GET"], path_prefix="/", credential="<name>")`. The code sends a placeholder.
- **Generation is slow** (video: minutes): run it as a job (`templates/job/run.py`) that submits the request, polls
  the vendor's job with backoff, downloads the result, writes it under `/workspace/out/`, and exits. A long poll needs
  the sandbox `timeout` to cover it.
- **Keep the output in Cere storage**, not only in the sandbox: the driver uploads `runs/<id>/out/` to the user's
  bucket after the run (`../../storage/SKILL.md`) and shares a presigned URL. The vendor's download URL often needs
  its host in the egress rules too (a media or CDN host: `external-providers.md` names the known ones; otherwise read
  the egress log's refusal and add it).
- Use Cere for the rest: write the prompt or storyboard with a chat model on Cere, check the result with
  `qwen38_27b` (frames of a video: ffmpeg in the sandbox, which `python:3.12-slim` lacks: `apt-get` needs the Debian
  hosts in the rules, or use an image that has it).
- Prove it like any job: the egress log shows the vendor host with the secret's credential added by the proxy, and
  the stored file's size and URL.
