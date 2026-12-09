# Ports, visibility and connect tokens

Docs: https://docs.compute.dev.ddcdragon.com/sandboxes/inbound-access.md when published; the contract is section
"Inbound access" of ddc-node `docs/compute/sandboxes/API.md`.

A server in a sandbox is reached at the sandbox ingress (live on devnet: HTTP, SSE, WebSocket, connect tokens):

```
https://<port>-<sandbox id>.sbx.compute.dev.ddcdragon.com/<path>      HTTP, SSE, streaming bodies
wss://<port>-<sandbox id>.sbx.compute.dev.ddcdragon.com/<path>        WebSocket
```

The request reaches the port as `/<path>`, with the `Host` the caller used. No raw TCP or SSH. The server listens
on `0.0.0.0:<port>`. Nothing is buffered; an open connection holds off the sandbox's `idle_timeout`.

## Visibility

| Visibility | Who gets through |
|---|---|
| `private` (default, every port) | a connect token for this sandbox and port, or the bucket owner's DDC token in `X-Auth-Token` |
| `public` | anyone with the URL; the app must authenticate callers itself |

API (the SDK and CLI 0.1.18 have no wrapper; newer ones add `ports=` at create and `cere sandbox port`):

```python
c = cere.default_client()
c.call("PUT", f"/v1/sandboxes/{sb.id}/ports", body={"ports": [{"port": 8000, "visibility": "private"}]})
t = c.call("POST", f"/v1/sandboxes/{sb.id}/connect-token", body={"port": 8000, "ttl_s": 3600})
# t = {"token": "sbxc_...", "expires_at": "...", "port": 8000, "url": "https://8000-sb-....sbx.compute.dev.ddcdragon.com/"}
```

- `ports` at create: `{"ports": [{"port": 8000, "visibility": "public"}]}` in the create body (newer SDK:
  `ports=`). `PUT .../ports` replaces the whole list; `{"ports": []}` makes all private. It applies within 5 s.
- A connect token: `port` 0 or absent opens every port; `ttl_s` 1 to 86400, default 3600. It is signed, not
  stored: it cannot be revoked, so keep it short and never print it. Write it to a 0600 file
  (`.cere/connect-token`) and pass it by reference: `-H "X-Sandbox-Token: $(cat .cere/connect-token)"`.

## Presenting the token

| Client | How |
|---|---|
| curl, SDKs, MCP and A2A clients | header `X-Sandbox-Token: sbxc_...` |
| browser navigation, browser WebSocket | `?sbx_token=sbxc_...`; the ingress strips it, relays, and sets an `HttpOnly` cookie for the page's later requests |
| Claude Code as an MCP client | `claude mcp add --transport http <name> <url>/mcp --header "X-Sandbox-Token: <token>"` |

The ingress removes `X-Sandbox-Token`, `sbx_token` and `X-Auth-Token` before the app sees the request, and passes
`Authorization` untouched for the app's own auth.

## Answers you may see

| Answer | Meaning |
|---|---|
| `401 {"code":"unauthorized"}` | no credential, or a malformed or expired one |
| `404 {"code":"not_found"}` | unknown sandbox, or a token for another sandbox or port |
| `409 {"code":"not_running"}` | the sandbox is starting or has ended |
| `502 {"code":"port_unreachable"}` | nothing listens on that port (listening on 127.0.0.1?) |
| `404 {"message":"Not Found"}` (no `code`) | the sandbox's node did not serve the relay. Check from inside the sandbox and report it with the sandbox id and node |
| `501 not_enabled` on connect-token | the cluster has no sandbox ingress |

Check a server from inside its sandbox, past the ingress:

```python
sb.exec("python", "-c", "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/health').read())")
```
