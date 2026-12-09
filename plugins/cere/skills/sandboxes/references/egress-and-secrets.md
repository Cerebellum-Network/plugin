# Egress rules and secrets

Docs: https://docs.compute.dev.ddcdragon.com/sandboxes/network-access.md and `/sandboxes/credentials.md`.

## Rules

A sandbox reaches nothing until a rule allows it. Every request goes through the egress proxy (the sandbox has
`HTTPS_PROXY` set and trusts the proxy's CA through `SSL_CERT_FILE=/etc/ddc/egress-ca.crt`, `NODE_EXTRA_CA_CERTS`,
`GIT_SSL_CAINFO`), and every request is logged, allowed or refused.

| Field | Rule |
|---|---|
| `host` | exact (`api.github.com`), or `*.example.com` (one more label) |
| `methods` | upper case, or `*`; `TRACE`, `TRACK`, `CONNECT` are never forwarded |
| `path_prefix` | optional, matched on path segments: `/repos/org/app` admits `/repos/org/app/...`, not `/repos/org/app-x` |
| `credential` | header mode: the proxy sets this secret's header on every request the rule allows |
| `placeholders` | placeholder mode: the sandbox names a secret per request with `cere:<name>` in a header |

CLI form: `host[:METHODS[:path_prefix[:credential]]]`, for example
`api.github.com:GET:/repos/:github` or `'mcp.slack.com:*::cere:slack-a,cere:slack-b'`. A method list is
comma-separated: `github.com:GET,POST:/psf/requests.git/`. SDK:
`cere.Allow(host, ["GET"], path_prefix="/repos/", credential="github")`, or the same CLI string.

Common sets:

| For | Rules |
|---|---|
| `pip install` | `pypi.org:GET:/simple/`, `files.pythonhosted.org:GET:/packages/` |
| `npm install` | `registry.npmjs.org:GET`; the proxy rate-limits big installs (429): `npm ci` from a lockfile, `NPM_CONFIG_MAXSOCKETS=3`, `NPM_CONFIG_FETCH_RETRIES=10` |
| `git clone https://github.com/o/r` | `github.com:GET,POST:/o/r.git/` (the POST to `git-upload-pack` is a fetch) |
| Cere inference (OpenAI API) | `inference-gateway.compute.dev.ddcdragon.com:POST:/openai/v1:ddc-inference` |
| Cere inference (Anthropic API) | `inference-gateway.compute.dev.ddcdragon.com:POST:/anthropic/:ddc-inference` |
| GitHub REST, read only | `api.github.com:GET:/repos/` (+ `:<secret>` for a token) |

Node: `fetch` (undici) ignores `HTTPS_PROXY` unless `NODE_USE_ENV_PROXY=1` is in the environment; without it
requests fail with `getaddrinfo EAI_AGAIN`. Python, curl, git, pip and npm use the proxy as they are.

Change a running sandbox's rules: `cere sandbox egress allow|remove|set <id> ...` or `sb.allow(...)`,
`sb.set_egress([...])`. It applies from the next request, also inside open connections. Narrow the rules after
the install step (keep only the model and the agent's hosts) when the agent runs untrusted input.

Refusals: a host no rule lists is refused at `CONNECT` (Python: `URLError: Tunnel connection failed: 403
Forbidden`); a method or path no rule allows gets `403 <METHOD> <host><path> is not allowed for this sandbox`.
Find them with `cere egress log --sandbox <id> --denied`.

Libraries that call home (update checks, telemetry, tracing) are refused and logged; harmless, but silence them
(the framework recipes list the variables), so the log shows only the agent's own traffic.

## Any public host

The rule host `*` admits every public host, still through the proxy: every request is logged, private and cluster
addresses stay blocked, and only port 443 is tunnelled. It is live on devnet.

- CLI 0.1.18: `--allow '*:GET'` (or `'*:GET,POST'`) on `cere sandbox create`, `cere sandbox egress allow <id> '*:GET'`.
  The next release adds `--allow-any-host` (all methods).
- SDK 0.1.18: `"*:GET"` or `{"host": "*", "methods": ["GET"]}` in `egress=[...]`; the next release adds
  `cere.Allow.any_host()`.
- It takes no `credential` and no `placeholders` (400: `a rule for every host cannot name a credential or
  placeholders; add a rule for the credential's own host`), and a secret cannot be bound to `*`.
- A more specific rule wins for its own requests: `[*, api.github.com GET /repos/ credential=github]` adds `github`
  on `GET api.github.com/repos/...`; a request that specific rule does not allow (another method or path) goes out
  under `*` without the credential. So keep the model rule (`inference-gateway... POST /openai/v1 ddc-inference`)
  next to `*`.
- A cluster that does not have it answers 400 `egress: rule host "*" is not a valid host name`: list the hosts
  instead, or add one at run time with `sb.allow("host:GET")`.

Use it when the agent must reach hosts nobody can list in advance (a URL a user pastes, web research), and say so to
the user: the sandbox can then send data to any public host. Prefer `GET` only unless the agent must post. Some
sites refuse clients without a browser-like `User-Agent` (Wikipedia answers 403 to Python's default): that 403
comes from the site, and the egress log shows the request `allowed` with status 403.

## Secrets

A secret is a header value the secrets manager holds, bound to the hosts it may be sent to. It never enters the
sandbox and is never returned by any API.

| Scope | Set with | Used by |
|---|---|---|
| bucket | `cere secret set NAME --header H --host HOST... (--bearer-stdin \| --value-stdin \| --bearer-file F \| --value-file F)` | any sandbox whose rule names it |
| agent | `--agent A` on `cere secret set` | runs labelled `cere.agent=A` |
| one sandbox | `--secrets-file F` at create (`[{"name","header","bearer" or "value","hosts"}]`), or `secrets=[cere.Secret.bearer(name, token, hosts=[...])]` | that sandbox; deleted when it ends |

- A name resolves narrowest first: the sandbox's own, then its agent's, then the bucket's.
- `cere secret set ddc-inference --from-login` stores the login token for the inference host. Run it again after
  each `cere login`: it expires with the login.
- Values never go on a command line: pipe them from an environment variable the user set
  (`printenv GITHUB_TOKEN | cere secret set github --header Authorization --host api.github.com --bearer-stdin`),
  or read them in the driver (`os.environ["GITHUB_TOKEN"]`) for a sandbox's own secret. Never `echo` one, never
  write one into the project. A `--secrets-file` is a temporary file outside the repo, deleted after the create.
- A rule naming a secret not bound to its host is refused at create: `400 credential_not_bound` (the message says
  which host to add).
- Header mode replaces whatever the sandbox sent in that header, so client libraries that insist on a key get
  `placeholder`. Placeholder mode (`Authorization: Bearer cere:slack-a`) tells two credentials for the same host
  apart.
- Rotate a sandbox's own secret while it runs: `cere sandbox secret set <id> <name> --bearer-stdin`.
- Audit: `GET /v1/secrets/audit` lists every write and release, never a value.

## Third-party APIs from a sandbox

- GitHub without a token is limited per source address, and every sandbox shares the proxy's addresses: expect
  `403 rate limit exceeded` soon. Check `cere secret list` for a GitHub secret the bucket already has (bound to
  `api.github.com`) and name it in the rule; else ask the user to store one. A stored token can be stale: a `401
  Bad credentials` from GitHub means the secret's value is dead (the egress log still shows it added), so tell the
  user to store it again, and fall back to unauthenticated calls for public data.
- A vendor key (TTS, search, Slack): bucket secret if it is the developer's, sandbox secret if it is one end
  user's. Label per-user runs (`user=<id>`) and read usage by label.
