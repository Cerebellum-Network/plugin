# Egress rules and secrets

Docs: `https://docs.<domain>/sandboxes/network-access.md` and `/sandboxes/credentials.md`. `<domain>`:
[network.md](network.md).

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
comma-separated: `github.com:GET,POST:/psf/requests/`. SDK:
`cere.Allow(host, ["GET"], path_prefix="/repos/", credential="github")`, or the same CLI string.

Common sets:

| For | Rules |
|---|---|
| `pip install` | `pypi.org:GET:/simple/`, `files.pythonhosted.org:GET:/packages/` |
| `npm install` | `registry.npmjs.org:GET`; big installs hit the per-sandbox rate limit (below): `npm ci` from a lockfile, `NPM_CONFIG_MAXSOCKETS=3`, `NPM_CONFIG_FETCH_RETRIES=10` |
| `git clone https://github.com/o/r` | `github.com:GET,POST:/o/r/` (git asks for `/o/r/info/refs`, then POSTs `/o/r/git-upload-pack`, which is a fetch) |
| `git clone https://github.com/o/r.git` | `github.com:GET,POST:/o/r.git/` (the path follows the URL as written; allow both if unsure) |
| Cere inference (OpenAI API) | `inference-gateway.<domain>:POST:/openai/v1:ddc-inference` |
| Cere inference (Anthropic API) | `inference-gateway.<domain>:POST:/anthropic/:ddc-inference` |
| GitHub REST, read only | `api.github.com:GET:/repos/` (+ `:<secret>` for a token) |

Node: `fetch` (undici) ignores `HTTPS_PROXY` unless `NODE_USE_ENV_PROXY=1` is in the environment; without it
requests fail with `getaddrinfo EAI_AGAIN`. Python, curl, git, pip and npm use the proxy as they are.

Change a running sandbox's rules: `cere sandbox egress allow|remove|set <id> ...` or `sb.allow(...)`,
`sb.set_egress([...])`. It applies from the next request, also inside open connections. Narrow the rules after
the install step (keep only the model and the agent's hosts) when the agent runs untrusted input.

Rate limit: the egress proxy caps each sandbox, across all hosts, at 600 requests a minute (burst 100) and 64
open tunnels; above that it answers `429` (`rate limit` or `too many open tunnels` in the egress log). Big package
installs and web-research agents meet it first: fewer parallel connections, retries with backoff.

Refusals: a host no rule lists is refused at `CONNECT` (Python: `URLError: Tunnel connection failed: 403
Forbidden`); a method or path no rule allows gets `403 <METHOD> <host><path> is not allowed for this sandbox`.
Find them with `cere egress log --sandbox <id> --denied`.

Libraries that call home (update checks, telemetry, tracing) are refused and logged; harmless, but silence them
(the framework recipes list the variables), so the log shows only the agent's own traffic.

## Any public host

The rule host `*` admits every public host, still through the proxy: every request is logged, private and cluster
addresses stay blocked, and only ports 443 (HTTPS) and 80 (plain HTTP, to which the proxy never adds a credential)
go out. Devnet's API accepts it today.

- CLI 0.1.18: `--allow '*:GET'` (or `'*:GET,POST'`) on `cere sandbox create`, `cere sandbox egress allow <id> '*:GET'`.
- SDK 0.1.18: `"*:GET"` or `{"host": "*", "methods": ["GET"]}` in `egress=[...]`.
- A `--allow-any-host` flag and `cere.Allow.any_host()` are proposed for the CLI and SDK (not merged, in no release
  yet). Don't use them unless `cere sandbox create --help` lists the flag.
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
| agent | `--agent A` on `cere secret set` (`Secret.set(..., agent="A")`) | sandboxes labelled `cere.agent=A` |
| one sandbox | `--secrets-file F` at create (`[{"name","header","bearer" or "value","hosts"}]`), or `secrets=[cere.Secret.bearer(name, token, hosts=[...])]` | that sandbox; deleted when it ends |

- A name resolves narrowest first: the sandbox's own, then its agent's, then the bucket's.
- Use an agent secret when one agent's runs need their own credential, apart from the bucket's (a bot's own Slack
  or GitHub token): store it with `--agent A` and create the agent's sandboxes with the label `cere.agent=A` beside
  `agent=A`. The platform matches agent secrets on `cere.agent` only; an agent without secrets of its own doesn't need
  that label. Its rules name the plain secret name. It separates credentials; it is not access control: any login of
  the bucket can create a sandbox with that label.
  <!-- Maintainers: when the deployed platform matches agent secrets on `agent=A` too, drop `cere.agent` here, in the
  table above and in lifecycle.md's label row. -->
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
  user's. Add a `user=<id>` label to per-user runs and read usage by label.
