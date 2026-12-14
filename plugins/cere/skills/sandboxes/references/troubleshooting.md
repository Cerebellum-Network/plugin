# Troubleshooting

Errors are `{"error": "<message>", "code": "<code>"}`; the CLI prints `error: <message>` and exits non-zero, the
SDK raises `cere.CereError` (`.status`, `.code`). Match on status and code.

| Symptom | Cause | Fix |
|---|---|---|
| `cere sandbox port ...` prints the `cere sandbox` help instead of acting, `Error: unknown flag: --allow-any-host`, `Sandbox.create() got an unexpected keyword argument 'ports'` | the feature is not in your cere release | ports: the API through `cere.default_client().call(...)` (see ports-and-ingress.md); any host: `--allow '*:GET'` |
| `cere version` older than 0.1.18 | an old `cere` earlier on `PATH` | `python3 -m venv .venv && .venv/bin/pip install -U cere`; call `.venv/bin/cere` |
| 401 `UNAUTHORIZED` | no login, or it expired | the user runs `cere login`; then `cere secret set ddc-inference --from-login` again |
| 403 `insufficient_balance` | the bucket owner's deposit is empty | stop; the user tops up in Developer Console › Billing (not fixable from code; don't retry) |
| 400 `unknown_credential` | a rule names a secret the bucket does not have | `cere secret list`; store it |
| 400 `credential_not_bound` | the secret is not bound to the rule's host | store it again with that `--host` added (the message names it) |
| 400 `invalid_request: egress: rule host "*" is not a valid host name` | this cluster has no any-host rule | list the hosts instead |
| 400 `a rule for every host cannot name a credential` | `credential` on the `*` rule | a separate rule for the credential's host |
| 403 from a site under `*`, egress log says `allowed` | the site refused the client (often no `User-Agent`) | send a `User-Agent` |
| 400 `unknown field "x" in the request body` | bodies are strict | fix the field name (`--help`, API docs) |
| 409 `limit_active_sandboxes` | too many running | `cere sandbox list --status running`; terminate leftovers |
| 409 `not_running` | the sandbox ended (timeout, idle timeout, exit) | `cere sandbox get ID` shows `exit_reason`; raise `--timeout` |
| 502 `egress_failure` at create | the egress proxy did not answer the resource manager | retry the create (with an `--idempotency-key` it is safe) |
| 503 `no_capacity` | no node has room for the request or disk | smaller `cpu`/`memory`/`disk`, or retry |
| `URLError: Tunnel connection failed: 403 Forbidden` | the host is not in the rules | add a rule, or report the refusal; `cere egress log --sandbox ID --denied` |
| `403 GET host/path is not allowed for this sandbox` | method or path outside the rule | widen the rule's methods or `path_prefix` |
| `502 credential missing` in the egress log | the secret the rule names was deleted | store it again |
| `CERTIFICATE_VERIFY_FAILED` | the client ignores `SSL_CERT_FILE` | pass the CA: `httpx.Client(verify=ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"]))`, `pip --cert /etc/ddc/egress-ca.crt`, Node reads `NODE_EXTRA_CA_CERTS` |
| model answers with empty `content` | reasoning used the whole `max_tokens` | `max_tokens` ≥ 1024; read `reasoning_content` only for debugging |
| model call `401`/`403` from the gateway | `ddc-inference` expired with the login, or the rule lacks `:ddc-inference` | `cere secret set ddc-inference --from-login`; check the rule |
| model call `503 overloaded` | gateway busy | retry with backoff (OpenAI SDK `max_retries`) |
| model call `429` with `Retry-After: 5` | 8 calls in flight on that model for the bucket, or the model at its ceiling | wait `Retry-After`; fewer calls at once |
| model call `502 upstream timeout` after ~120 s, from a sandbox | the egress proxy's wait for response headers | `stream=True`, or ask for less |
| model call `504` | the gateway's 5-minute limit per call | shorter answers, smaller prompts |
| model call `413` | body over 32 MiB | send less |
| `RuntimeError: the exec stream ended without an exit event` | a streamed exec's connection dropped (seen once after ~100 s of silence) | run long commands detached and follow with `ex.stream()`, which reconnects from byte offsets |
| `OSError: [Errno 28] No space left on device` | disk full | `--disk 2048` |
| exit kind `oom` (`exit_reason` says the memory limit was reached) | memory limit reached | raise `--memory-limit` |
| Node `getaddrinfo EAI_AGAIN <host>` | Node's `fetch` bypasses the proxy | `NODE_USE_ENV_PROXY=1` in the sandbox env |
| `429` from the egress proxy (`rate limit` or `too many open tunnels` in the egress log), often during `npm install` | the per-sandbox cap: 600 requests a minute (burst 100), 64 open tunnels | `npm ci` with a lockfile, `NPM_CONFIG_MAXSOCKETS=3`, `NPM_CONFIG_FETCH_RETRIES=10`; fewer parallel requests |
| pip `Could not find a version` with nothing else | `pypi.org` or `files.pythonhosted.org` rule missing | add both rules |
| ingress `502 bad_gateway` | the relay to the node failed | verify inside the sandbox; report with the sandbox id |
| ingress `502 port_unreachable` | the server listens on 127.0.0.1 or another port | bind `0.0.0.0:<port>` |
| the cere plugin's hook refused a tool call | the call would have put a key into a sandbox | do what its message says: a secret bound to the host, named in an egress rule, and a placeholder in the sandbox |

Collect for a bug report: sandbox id, the command, the exact error line, `cere --json sandbox get ID`
(`exit_reason`, `node`), and `cere egress log --sandbox ID --denied`. Never include a token (and never
`cere --json whoami`, which prints it).
