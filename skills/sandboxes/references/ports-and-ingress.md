# Ports, visibility and connect tokens

The docs have no page on inbound access yet; check `https://docs.<domain>/llms.txt` for one, and
`/reference/http-api.md` for the endpoints. `<domain>`: [network.md](network.md).

A server in a sandbox is reached at the sandbox ingress (live on devnet: HTTP, SSE, WebSocket, connect tokens):

```
https://<port>-<sandbox id>.sbx.<domain>/<path>      HTTP, SSE, streaming bodies
wss://<port>-<sandbox id>.sbx.<domain>/<path>        WebSocket
```

The request reaches the port as `/<path>`, with the `Host` the caller used. No raw TCP or SSH. The server listens
on `0.0.0.0:<port>`. Nothing is buffered; an open connection holds off the sandbox's `idle_timeout`.

## Visibility

| Visibility | Who gets through |
|---|---|
| `private` (default, every port) | a connect token for this sandbox and port, or the bucket owner's login or access token in `X-Auth-Token` |
| `public` | anyone with the URL; the app must authenticate callers itself |

API (the SDK and CLI 0.1.18 have no wrapper; releases newer than 0.1.18 may add `ports=` at create and
`cere sandbox port`, so check `--help`):

```python
c = cere.default_client()
c.call("PUT", f"/v1/sandboxes/{sb.id}/ports", body={"ports": [{"port": 8000, "visibility": "private"}]})
t = c.call("POST", f"/v1/sandboxes/{sb.id}/connect-token", body={"port": 8000, "ttl_s": 3600})
# t = {"token": "sbxc_...", "expires_at": "...", "port": 8000, "url": "https://8000-sb-....sbx.<domain>/"}
```

- `ports` at create: `{"ports": [{"port": 8000, "visibility": "public"}]}` in the create body (newer SDK:
  `ports=`). `PUT .../ports` replaces the whole list; `{"ports": []}` makes all private. It applies within 5 s.
- A connect token: `port` 0 or absent opens every port; `ttl_s` 1 to 86400, default 3600. It is signed, not
  stored: it cannot be revoked, so keep it short and never print it. Write it to a file created with mode 0600
  (`.cere/connect-token`; the service template does) and pass it by reference:
  `-H "X-Sandbox-Token: $(cat .cere/connect-token)"`.

## Presenting the token

| Client | How |
|---|---|
| curl, SDKs, MCP and A2A clients | header `X-Sandbox-Token: sbxc_...` |
| browser navigation, browser WebSocket | `?sbx_token=sbxc_...`; the ingress strips it, relays, and sets an `HttpOnly` cookie for the page's later requests |
| Claude Code as an MCP client | a `.mcp.json` entry with `"headersHelper": "printf '{\"X-Sandbox-Token\":\"%s\"}' \"$(cat .cere/connect-token)\""`: Claude Code reads the file when it connects and again on a `401`, so the token is not in shell history or in clear text in its config. Not `claude mcp add --header "X-Sandbox-Token: <token>"`, which stores it in clear text and breaks when it expires |

The ingress removes `X-Sandbox-Token`, `sbx_token` and `X-Auth-Token` before the app sees the request, and passes
`Authorization` untouched for the app's own auth.

## Answers you may see

| Answer | Meaning |
|---|---|
| `401 {"code":"unauthorized"}` | no credential, or a malformed or expired one |
| `404 {"code":"not_found"}` | unknown sandbox, or a token for another sandbox or port |
| `404 {"code":"bad_host"}` | the host name is not `<port>-<sandbox id>.sbx.<domain>` |
| `409 {"code":"not_running"}` | the sandbox is starting or has ended |
| `429 {"code":"too_many_requests"}` | too many requests to the ingress; back off |
| `502 {"code":"port_unreachable"}` | nothing listens on that port (listening on 127.0.0.1?) |
| `502 {"code":"bad_gateway"}` | the relay to the sandbox's node failed. Check from inside the sandbox and report it with the sandbox id |
| `501 not_enabled` on connect-token | the cluster has no sandbox ingress |

Check a server from inside its sandbox, past the ingress:

```python
sb.exec("python", "-c", "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8000/health').read())")
```
