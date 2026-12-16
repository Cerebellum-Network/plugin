"""Run the server in ./agent as a service on a Cere sandbox, reachable at its sandbox ingress URL.

    python serve.py up [--minutes 60] [--public]   create, upload, install, start, open the port, check it
                                                   (refuses while the service in .cere/service.json still runs)
    python serve.py status                         the sandbox, the server process, and a check through the ingress
    python serve.py logs                           the server's output so far
    python serve.py token [--ttl 3600]             mint a new connect token (written to .cere/connect-token)
    python serve.py down                           terminate the sandbox and print what it was billed

The server listens on 0.0.0.0:PORT inside the sandbox. The ingress serves it at https://PORT-<sandbox id>.sbx.<domain>.
The port is private unless --public: a caller then needs a connect token in the X-Sandbox-Token header (or
?sbx_token= for a browser or a WebSocket). The token is written to .cere/connect-token (created with mode 0600),
never printed. The server gets PUBLIC_URL and PORT in its environment, for an A2A agent card or absolute links.

The model key is the bucket secret ddc-inference, added by the egress proxy: the sandbox holds a placeholder.
The network (devnet today) comes from your cere login; set CERE_DOMAIN to override it.
Before the first run: pip install cere (0.1.18 or newer) and cere login. If the agent calls Cere's models (the
GATEWAY rule in EGRESS): cere secret set ddc-inference --from-login. The driver checks every secret EGRESS names.
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import cere


def cere_domain() -> str:
    """The network's domain: CERE_DOMAIN, else the login's API URL (api.<domain> or agent-gateway.<domain>) minus its
    first label."""
    if os.environ.get("CERE_DOMAIN"):
        return os.environ["CERE_DOMAIN"]
    host = urllib.parse.urlsplit(cere.default_client().api_url).hostname or ""
    if not host.startswith(("api.", "agent-gateway.")):
        sys.exit(f"cannot tell the network from the API URL {host!r}: set CERE_DOMAIN")
    return host.split(".", 1)[1]


HERE = Path(__file__).resolve().parent
AGENT_DIR = HERE / "agent"
STATE = HERE / ".cere"
AGENT_NAME = "fw-mastra"             # label agent=<AGENT_NAME> on every run: finds them and adds up their cost
IMAGE = "node:22-bookworm-slim"      # Node 22.21+ (or 24+) for NODE_USE_ENV_PROXY
PORT = 4111
HEALTH_PATH = "/health"              # Mastra answers 200 here
SERVER = ["node", ".mastra/output/index.mjs"]   # the output of `mastra build`
CERE_DOMAIN = cere_domain()          # the login's network (devnet today)
GATEWAY = f"inference-gateway.{CERE_DOMAIN}"
CREDENTIAL = "ddc-inference"         # Cere's models; stored with: cere secret set ddc-inference --from-login
SANDBOX_DOMAIN = f"sbx.{CERE_DOMAIN}"

EGRESS = [
    cere.Allow("registry.npmjs.org", ["GET"]),   # npm install (and the second one inside `mastra build`)
    # Cere's models. Drop this rule if the agent calls none: then it needs no ddc-inference secret.
    cere.Allow(GATEWAY, ["POST"], path_prefix="/openai/v1", credential=CREDENTIAL),
    # The server's own hosts, as narrow as it needs.
]
# Never uploaded. Folders: local tooling and outputs. Files: anything that may hold a secret. A key for a local
# run belongs in your shell's environment, never in a file inside agent/.
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "runs", ".cere", ".mastra"}
SKIP_FILES = [".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "secrets*.json", "credentials*.json",
              ".npmrc", ".pypirc", ".netrc", "id_rsa*", "id_ed25519*"]


def missing_secrets() -> list[str]:
    """The secrets the rules in EGRESS name that the bucket does not have (none named: no API call)."""
    named = {name for r in EGRESS for name in r.credentials()}   # credential=, and placeholders=[...] too
    return sorted(named - {s["name"] for s in cere.Secret.list()}) if named else []


def how_to_store(name: str) -> str:
    if name == CREDENTIAL:
        return f"cere secret set {name} --from-login"
    return (f"the user runs `cere secret set {name} --header <header> --host <host> --value-stdin` "
            "in their own shell, with the vendor's key on stdin")


def say(step: str, *lines: str) -> None:
    for i, line in enumerate(lines or ("",)):
        print(f"{step if i == 0 else '':<8} {line}", flush=True)


def state() -> dict:
    try:
        return json.loads((STATE / "service.json").read_text())
    except FileNotFoundError:
        sys.exit("no service: run python serve.py up")


def to_upload(root: Path) -> tuple[list[Path], list[str]]:
    """The files under root to upload, and the secret-like ones left out."""
    files, held = [], []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root)
        if not p.is_file() or SKIP_DIRS.intersection(rel.parts):
            continue
        if any(fnmatch.fnmatch(p.name, pat) for pat in SKIP_FILES):
            held.append(rel.as_posix())
        else:
            files.append(p)
    return files, held


def write_private(path: Path, text: str) -> None:
    """Write a file only its owner can read: mode 0600 from the moment it exists."""
    path.parent.mkdir(mode=0o700, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)  # an older file keeps its mode through O_CREAT
        os.write(fd, text.encode())
    finally:
        os.close(fd)


def save_token(sb_id: str, ttl: int) -> dict:
    """A connect token for PORT (POST /v1/sandboxes/{id}/connect-token; the SDK 0.1.18 has no wrapper)."""
    t = cere.default_client().call("POST", f"/v1/sandboxes/{sb_id}/connect-token", body={"port": PORT, "ttl_s": ttl})
    write_private(STATE / "connect-token", t["token"])
    return t


def wait_for_usage(sb: cere.Sandbox, wait_s: float = 90) -> dict:
    """Usage records come once a minute and the last up to a minute after the end: wait for them."""
    def parse(t: str) -> dt.datetime:
        return dt.datetime.fromisoformat(t.replace("Z", "+00:00"))

    life = (parse(sb.ended_at) - parse(sb.started_at)).total_seconds() if sb.ended_at and sb.started_at else 0
    deadline = time.monotonic() + wait_s
    while True:
        totals = cere.usage.summary(sandbox_id=sb.id)["totals"]
        if totals.get("wall_s", 0) >= life - 1 or time.monotonic() > deadline:
            return totals
        time.sleep(5)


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
    if (STATE / "service.json").exists():
        old = state()
        try:
            running = cere.Sandbox.from_id(old["sandbox"]).status in ("starting", "running")
        except cere.CereError:
            running = False
        if running:
            sys.exit(f"a service is already up in {old['sandbox']} ({old['url']}): "
                     "use it, or run `python serve.py down` first")
    if missing := missing_secrets():
        sys.exit("The bucket has no secret " + ", ".join(missing) + ", which EGRESS names. Store it once: "
                 + "; ".join(how_to_store(n) for n in missing))
    sb = cere.Sandbox.create(
        image=IMAGE, cpu=1, memory=1024, cpu_limit=2, memory_limit=2048, disk=2048,
        timeout=args.minutes * 60, workdir="/workspace", egress=EGRESS,
        env={"OPENAI_BASE_URL": f"https://{GATEWAY}/openai/v1", "OPENAI_API_KEY": "placeholder",
             "MODEL": args.model,
             "MASTRA_TELEMETRY_DISABLED": "1",   # silences the `mastra build` step's telemetry
             "NODE_USE_ENV_PROXY": "1",   # node's fetch ignores HTTPS_PROXY unless told to use it (Node >= 22.21)
             "NPM_CONFIG_AUDIT": "false", "NPM_CONFIG_FUND": "false",
             # the egress proxy caps each sandbox (600 requests a minute, burst 100, 64 open tunnels; 429 above):
             # fewer parallel requests, patient retries
             "NPM_CONFIG_MAXSOCKETS": "3", "NPM_CONFIG_FETCH_RETRIES": "10",
             "NPM_CONFIG_FETCH_RETRY_MINTIMEOUT": "2000", "NPM_CONFIG_FETCH_RETRY_MAXTIMEOUT": "20000"},
        labels={"agent": AGENT_NAME},   # add others beside it: user=, run=
    )
    url = f"https://{PORT}-{sb.id}.{SANDBOX_DOMAIN}"
    ok = False
    try:  # everything after create is inside the try: a failed start terminates the sandbox
        say("sandbox", f"{sb.id} running on node {sb.node[:12]}; ends in {args.minutes} min unless `serve.py down`")
        files, held = to_upload(AGENT_DIR)
        for p in files:
            sb.write_file(f"/workspace/agent/{p.relative_to(AGENT_DIR).as_posix()}", p.read_bytes())
        say("upload", f"{len(files)} files",
            *([f"not uploaded (may hold a secret): {', '.join(held)}"] if held else []))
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
        write_private(STATE / "service.json", json.dumps(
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
    (STATE / "connect-token").unlink(missing_ok=True)
    (STATE / "service.json").unlink(missing_ok=True)
    say("end", f"{sb.id} {sb.status}: {sb.exit_reason}")
    eg = cere.egress.summary(sb.id)
    say("egress", f"{eg['requests']} requests, {eg['denied']} refused",
        *[f"credential {c['credential']} added to {c['requests']} requests" for c in eg["by_credential"]])
    say("usage", "waiting for the final usage record (up to 90 s)...")
    u = wait_for_usage(sb)
    say("usage", f"billed {u.get('billed_cpu_s', 0):.1f} CPU-s, {u.get('billed_ram_gib_s', 0):.1f} GiB-s "
                 f"over {u.get('wall_s', 0):.0f} s; peak {u.get('cpu_peak', 0):.2f} vCPU, "
                 f"{u.get('memory_peak_mib', 0):.0f} MiB")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("up")
    u.add_argument("--minutes", type=int, default=60, help="the sandbox's timeout (default 60)")
    u.add_argument("--public", action="store_true", help="no connect token needed: the server does its own auth")
    u.add_argument("--ttl", type=int, default=3600, help="connect token lifetime in seconds (max 86400)")
    u.add_argument("--model", default="glm-5.3", help="a chat model available on the gateway (GET /api/v1/models)")
    sub.add_parser("status")
    sub.add_parser("logs")
    t = sub.add_parser("token")
    t.add_argument("--ttl", type=int, default=3600)
    sub.add_parser("down")
    args = ap.parse_args()
    return {"up": up, "status": status, "logs": logs, "token": token, "down": down}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
