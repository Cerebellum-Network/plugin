# Agent shapes on Cere

Every shape is one sandbox (a gVisor container on a node) created by a driver on the developer's machine. The
sandbox's main process is `sleep infinity`; the driver uploads the code and runs it as an exec. That way the
sandbox outlives a crash of the agent, and the driver can read its files before it terminates it.

## Job: run to completion

- Driver: `templates/job/run.py`. Create → upload `agent/` → `pip install` → start the entry point detached and
  follow its output (reconnects if the connection drops during a long model call) → copy `/workspace/out/` → terminate with the result as the reason → print usage and egress.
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
- Many jobs at once (fan-out): one sandbox per item, a label per run (`run=<id>`), `cere limits` caps how many are
  active (20 by default; a create over it is 409 `limit_active_sandboxes`), then
  `cere usage summary --label run=<id>`. Example: ddc-node `examples/use-cases/parallel-agents`.

## Service: a server on a port

- Driver: `templates/service/serve.py up|status|logs|token|down`. Create → upload → install → start the server as a
  **detached exec with `timeout=0`** (an exec's default timeout is 1 h, after which it is reported exited) → wait
  until it answers on `127.0.0.1:PORT` inside the sandbox → set the port's visibility → mint a connect token →
  check through the ingress.
- The server must listen on `0.0.0.0`, not `127.0.0.1`.
- URL: `https://<port>-<sandbox id>.sbx.compute.dev.ddcdragon.com/<path>`. HTTP and WebSocket only, no raw TCP.
  The sandbox id is known only after create, so the driver passes `PUBLIC_URL` to the server's exec: an A2A card's
  `url` must be this public URL, never `localhost`.
- Who may call it:
  - **private** (the default for every port): the caller sends a connect token, `X-Sandbox-Token: sbxc_...`
    (header), or `?sbx_token=` (query; for a browser or a WebSocket, which cannot set headers; the ingress then
    sets a cookie and strips the parameter). Mint it with `POST /v1/sandboxes/{id}/connect-token`
    `{"port": 8000, "ttl_s": 3600}` (1 s to 24 h). It cannot be revoked before it expires, so keep it short.
    The bucket owner's DDC token in `X-Auth-Token` also works.
  - **public**: no platform credential at all; the app must authenticate callers itself. Use it only when asked.
  - The ingress strips its own credentials and passes `Authorization` untouched, so the app can use
    `Authorization` for its own auth.
- With cere 0.1.18 neither the SDK nor the CLI wraps ports or connect tokens: the template calls the API with
  `cere.default_client().call(...)`. Newer releases add `ports=` to `Sandbox.create` and `cere sandbox port`.
- Lifetime: a service bills while it runs. Give it `--minutes`, tell the user, and `down` it when the test is over
  unless they asked to keep it. `timeout=0` (no timeout) only when the user wants it to stay up.
- Clients:
  - MCP (Claude Code): `claude mcp add --transport http <name> https://8000-<id>.sbx.compute.dev.ddcdragon.com/mcp --header "X-Sandbox-Token: <token>"`.
  - A2A: fetch `<url>/.well-known/agent-card.json` with the header, then JSON-RPC `message/send`.
  - HTTP: `curl -H "X-Sandbox-Token: $(cat .cere/connect-token)" <url>/...`.
- The ingress is live on devnet: HTTP, SSE and WebSocket, connect tokens in the header, `?sbx_token=` and the
  cookie. Always prove a service through it, the way its client will call it.
- **If the ingress does not relay.** It answers `401 unauthorized` without a credential and `404 not_found` for an
  unknown sandbox. If it answers `404 {"message":"Not Found"}` (no `code`) while the in-sandbox check passes,
  the sandbox's node does not serve the relay: say so, quote the answer, and prove the service from inside the
  sandbox (`sb.exec("python", "-c", "<client against
  http://127.0.0.1:PORT>")`). `502 port_unreachable` means nothing listens on that port.

## Live: WebSocket audio or streams

- Same driver and URL as a service, with `wss://`. A browser passes the token as `?sbx_token=`.
- Speech to text on Cere: `POST /openai/v1/audio/transcriptions`, model `parakeet-tdt-0.6b-v3`, whole files
  (multipart `file`, `model`). It is not streaming: cut audio at pauses (voice activity detection) and send each
  utterance; keep each request under the gateway's 1 MB limit (about 30 s of 16 kHz mono PCM16 WAV). Expect
  about 1.5 to 2 s per utterance.
- Chat: `glm-5.3-flash` for latency.
- Text to speech: Cere serves no TTS model. Return text, or call an external TTS through an egress rule whose
  credential is a sandbox secret (the key never enters the sandbox).
- WebSockets out of the sandbox (to a vendor) work through the egress proxy like any request: the rule needs `GET`
  on the host.
- Example with a browser client: ddc-node `examples/use-cases/meeting-notes`.

## Agent definition (experimental)

When the agent is "Claude Code (or another harness) with this prompt, these tools and these hosts", a
`cere.agent/v1` JSON definition and `cere agent run -f agent.json "<input>"` need no code. The model is reached
through `/anthropic` with the `ddc-inference` credential. Experimental: read
https://docs.compute.dev.ddcdragon.com/experimental/agents.md before using it.
