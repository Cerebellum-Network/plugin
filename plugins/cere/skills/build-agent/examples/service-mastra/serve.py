"""Run the server in ./agent as a service on a Cere sandbox, reachable at its sandbox ingress URL.

    python serve.py up [--minutes 60] [--public]   create, upload, install, start, open the port, check it
    python serve.py status                         the sandbox, the server process, and a check through the ingress
    python serve.py logs                           the server's output so far
    python serve.py token [--ttl 3600]             mint a new connect token (written to .cere/connect-token)
    python serve.py down                           terminate the sandbox and print what it used

The server listens on 0.0.0.0:PORT inside the sandbox. The ingress serves it at
https://PORT-<sandbox id>.sbx.compute.dev.ddcdragon.com. The port is private unless --public: a caller then
needs a connect token in the X-Sandbox-Token header (or ?sbx_token= for a browser or a WebSocket). The token
is written to .cere/connect-token (mode 0600), never printed. The server gets PUBLIC_URL and PORT in its
environment, for an A2A agent card or absolute links.

The model key is the bucket secret ddc-inference, added by the egress proxy: the sandbox holds a placeholder.
Before the first run: pip install cere==0.1.18, cere login, cere secret set ddc-inference --from-login.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import cere

HERE = Path(__file__).resolve().parent
AGENT_DIR = HERE / "agent"
STATE = HERE / ".cere"
APP = "fw-mastra"
IMAGE = "node:22-bookworm-slim"
PORT = 4111
HEALTH_PATH = "/health"              # Mastra answers 200 here
SERVER = ["node", ".mastra/output/index.mjs"]   # the output of `mastra build`
GATEWAY = "inference-gateway.compute.dev.ddcdragon.com"
CREDENTIAL = "ddc-inference"
SANDBOX_DOMAIN = "sbx.compute.dev.ddcdragon.com"

EGRESS = [
    cere.Allow("registry.npmjs.org", ["GET"]),   # npm install (and the second one inside `mastra build`)
    cere.Allow(GATEWAY, ["POST"], path_prefix="/openai/v1", credential=CREDENTIAL),
    # The server's own hosts, as narrow as it needs.
]
SKIP = {".venv", "venv", "__pycache__", ".git", "node_modules", "runs", ".cere", ".mastra"}


def say(step: str, *lines: str) -> None:
    for i, line in enumerate(lines or ("",)):
        print(f"{step if i == 0 else '':<8} {line}", flush=True)


def state() -> dict:
    try:
        return json.loads((STATE / "service.json").read_text())
    except FileNotFoundError:
        sys.exit("no service: run python serve.py up")


def save_token(sb_id: str, ttl: int) -> dict:
    """A connect token for PORT (POST /v1/sandboxes/{id}/connect-token; the SDK 0.1.18 has no wrapper)."""
    t = cere.default_client().call("POST", f"/v1/sandboxes/{sb_id}/connect-token", body={"port": PORT, "ttl_s": ttl})
    STATE.mkdir(exist_ok=True)
    path = STATE / "connect-token"
    path.write_text(t["token"])
    os.chmod(path, 0o600)
    return t


def set_port(sb_id: str, visibility: str) -> None:
    """Who may reach PORT at the ingress (PUT /v1/sandboxes/{id}/ports; no SDK wrapper in 0.1.18)."""
    cere.default_client().call("PUT", f"/v1/sandboxes/{sb_id}/ports",
                               body={"ports": [{"port": PORT, "visibility": visibility}]})


def check_ingress(url: str, public: bool) -> tuple[bool, str]:
    """GET HEALTH_PATH through the ingress. Returns (ok, what happened)."""
    headers = {} if public else {"X-Sandbox-Token": (STATE / "connect-token").read_text().strip()}
    try:
        with urllib.request.urlopen(urllib.request.Request(url + HEALTH_PATH, headers=headers), timeout=20) as r:
            return True, f"{r.status} {r.read(200).decode(errors='replace').strip()}"
    except urllib.error.HTTPError as e:
        return False, f"{e.code} {e.read(300).decode(errors='replace').strip()}"
    except OSError as e:
        return False, str(e)


def check_inside(sb: cere.Sandbox) -> tuple[bool, str]:
    """GET HEALTH_PATH from inside the sandbox, past the ingress."""
    code = (f"fetch('http://127.0.0.1:{PORT}{HEALTH_PATH}').then(async r => console.log(r.status, (await r.text()).slice(0, 200)))"
            ".catch(e => { console.error(e.message); process.exit(1) })")
    p = sb.exec("node", "-e", code, timeout=15)
    out, err = p.output()
    return p.wait() == 0, (out or err).strip().splitlines()[-1] if (out or err).strip() else ""


def up(args: argparse.Namespace) -> int:
    if CREDENTIAL not in {s["name"] for s in cere.Secret.list()}:
        sys.exit(f"The bucket has no {CREDENTIAL!r} secret. Store it once: cere secret set {CREDENTIAL} --from-login")
    sb = cere.Sandbox.create(
        image=IMAGE, cpu=1, memory=1024, cpu_limit=2, memory_limit=2048, disk=2048,
        timeout=args.minutes * 60, workdir="/workspace", egress=EGRESS,
        env={"OPENAI_BASE_URL": f"https://{GATEWAY}/openai/v1", "OPENAI_API_KEY": "placeholder",
             "MODEL": args.model, "MASTRA_TELEMETRY_DISABLED": "1",
             "NODE_USE_ENV_PROXY": "1",   # node's fetch ignores HTTPS_PROXY unless told to use it (Node >= 22.21)
             "NPM_CONFIG_AUDIT": "false", "NPM_CONFIG_FUND": "false",
             # the egress proxy rate-limits registry.npmjs.org (429): fewer parallel requests, patient retries
             "NPM_CONFIG_MAXSOCKETS": "3", "NPM_CONFIG_FETCH_RETRIES": "10",
             "NPM_CONFIG_FETCH_RETRY_MINTIMEOUT": "2000", "NPM_CONFIG_FETCH_RETRY_MAXTIMEOUT": "20000"},
        labels={"app": APP},
    )
    url = f"https://{PORT}-{sb.id}.{SANDBOX_DOMAIN}"
    say("sandbox", f"{sb.id} running on node {sb.node[:12]}; ends in {args.minutes} min unless `serve.py down`")
    ok = False
    try:
        for p in sorted(AGENT_DIR.rglob("*")):
            if p.is_file() and not SKIP.intersection(p.relative_to(AGENT_DIR).parts):
                sb.write_file(f"/workspace/agent/{p.relative_to(AGENT_DIR).as_posix()}", p.read_bytes())
        t = time.monotonic()
        for step in (["npm", "ci", "--loglevel=error"], ["npx", "mastra", "build"]):
            p = sb.exec(*step, timeout=900, workdir="/workspace/agent")
            out, err = p.output()
            if p.wait() != 0:
                say("install", f"{' '.join(step)} failed:", *(err or out).strip().splitlines()[-10:])
                return 1
        say("install", f"npm install + mastra build in {time.monotonic() - t:.0f} s")
        server = sb.exec(*SERVER, detach=True, timeout=0, workdir="/workspace/agent",
                         env={"PORT": str(PORT), "PUBLIC_URL": url})
        say("server", f"started as detached exec {server.exec_id}")
        deadline = time.monotonic() + 90
        while not (inside := check_inside(sb))[0]:
            if server.refresh().status == "exited" or time.monotonic() > deadline:
                o = server.output()
                say("server", "did not come up:", *(o.stdout + o.stderr).strip().splitlines()[-15:])
                return 1
            time.sleep(2)
        say("inside", f"GET http://127.0.0.1:{PORT}{HEALTH_PATH} -> {inside[1]}")

        set_port(sb.id, "public" if args.public else "private")
        STATE.mkdir(exist_ok=True)
        (STATE / "service.json").write_text(json.dumps(
            {"sandbox": sb.id, "exec": server.exec_id, "url": url, "port": PORT, "public": args.public}, indent=2))
        if not args.public:
            t = save_token(sb.id, args.ttl)
            say("token", f"connect token for port {PORT} in .cere/connect-token, expires {t['expires_at']}")
        time.sleep(6)  # the ingress caches a sandbox's ports for up to 5 s
        ok, what = check_ingress(url, args.public)
        say("ingress", f"GET {url}{HEALTH_PATH} -> {what}")
        if not ok:
            say("", "The server runs (checked from inside the sandbox) but the ingress did not reach it.",
                "Report this with the sandbox id; the service is still usable from inside the sandbox.")
        say("url", url, "" if args.public else 'call it with: -H "X-Sandbox-Token: $(cat .cere/connect-token)"')
        ok = True
        return 0
    finally:
        if not ok:
            sb.terminate(reason="service failed to start")
            say("end", f"{sb.id} terminated: {sb.exit_reason}")


def status(_: argparse.Namespace) -> int:
    s = state()
    sb = cere.Sandbox.from_id(s["sandbox"])
    say("sandbox", f"{sb.id} {sb.status} {sb.exit_reason or ''}".strip())
    if sb.status != "running":
        return 1
    ex = sb.get_exec(s["exec"])
    say("server", f"exec {ex.exec_id} {ex.status} exit={ex.exit_code}")
    say("inside", check_inside(sb)[1])
    say("ingress", check_ingress(s["url"], s["public"])[1])
    return 0


def logs(_: argparse.Namespace) -> int:
    s = state()
    o = cere.Sandbox.from_id(s["sandbox"]).get_exec(s["exec"]).output()
    print(o.stdout, end="")
    print(o.stderr, end="", file=sys.stderr)
    return 0


def token(args: argparse.Namespace) -> int:
    t = save_token(state()["sandbox"], args.ttl)
    say("token", f"written to .cere/connect-token, expires {t['expires_at']}")
    return 0


def down(_: argparse.Namespace) -> int:
    s = state()
    sb = cere.Sandbox.from_id(s["sandbox"]).terminate(reason="service stopped")
    say("end", f"{sb.id} {sb.status}: {sb.exit_reason}")
    eg = cere.egress.summary(sb.id)
    say("egress", f"{eg['requests']} requests, {eg['denied']} refused",
        *[f"credential {c['credential']} added to {c['requests']} requests" for c in eg["by_credential"]])
    u = sb.usage()
    say("usage", str(u))
    (STATE / "connect-token").unlink(missing_ok=True)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("up")
    u.add_argument("--minutes", type=int, default=60, help="the sandbox's timeout (default 60)")
    u.add_argument("--public", action="store_true", help="no connect token needed: the server does its own auth")
    u.add_argument("--ttl", type=int, default=3600, help="connect token lifetime in seconds (max 86400)")
    u.add_argument("--model", default="glm-5.3")
    sub.add_parser("status")
    sub.add_parser("logs")
    t = sub.add_parser("token")
    t.add_argument("--ttl", type=int, default=3600)
    sub.add_parser("down")
    args = ap.parse_args()
    return {"up": up, "status": status, "logs": logs, "token": token, "down": down}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
