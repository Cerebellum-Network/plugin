"""Run the agent in ./agent as one job on a Cere sandbox, and print what the platform recorded.

    python run.py "the task or question"          # input goes to /workspace/input.txt
    python run.py --model glm-5.3-flash "..."

Steps:
  1. Create a sandbox from a public image with the egress rules in EGRESS. The model key is the
     bucket secret ddc-inference: the egress proxy adds it to calls to the inference gateway, so the
     sandbox holds only a placeholder.
  2. Upload ./agent and the input, install agent/requirements.txt from PyPI through the proxy.
  3. Run the agent's entry point and stream its output.
  4. Copy what it wrote under /workspace/out/ to runs/<sandbox id>/, then terminate the sandbox with the
     result as its exit reason. /workspace/out/ is retained for 24 h however the sandbox ends.
  5. Print and save the proof: sandbox id, exit reason, egress summary (with the refused requests and the
     requests the credential was added to) and billed usage.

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
import urllib.parse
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
AGENT_NAME = "my-agent"              # label agent=<AGENT_NAME> on every run: finds them and adds up their cost
IMAGE = "python:3.12-slim"
CERE_DOMAIN = cere_domain()          # the login's network (devnet today)
GATEWAY = f"inference-gateway.{CERE_DOMAIN}"
CREDENTIAL = "ddc-inference"         # Cere's models; stored with: cere secret set ddc-inference --from-login
ENTRY = ["python", "/workspace/agent/agent.py"]
OUT = "/workspace/out/"              # the agent writes its results here; kept after the sandbox ends
SANDBOX_TIMEOUT = 900                # seconds for the whole job, install included
AGENT_TIMEOUT = 600

# Only these are reachable; everything else is refused by the egress proxy and logged.
EGRESS = [
    cere.Allow("pypi.org", ["GET"], path_prefix="/simple/"),
    cere.Allow("files.pythonhosted.org", ["GET"], path_prefix="/packages/"),
    # Cere's models. Drop this rule if the agent calls none: then it needs no ddc-inference secret.
    cere.Allow(GATEWAY, ["POST"], path_prefix="/openai/v1", credential=CREDENTIAL),
    # The agent's own hosts, as narrow as it needs, for example:
    # cere.Allow("api.github.com", ["GET"], path_prefix="/repos/"),
]
# Never uploaded. Folders: local tooling and outputs. Files: anything that may hold a secret. A key for a local
# run belongs in your shell's environment, never in a file inside agent/.
SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules", "runs", ".cere", ".pytest_cache"}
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


class Trace:
    """Prints each step with the time since the start, and keeps the lines for trace.txt."""

    def __init__(self) -> None:
        self.start = time.monotonic()
        self.lines: list[str] = []

    def __call__(self, step: str, *lines: str) -> None:
        stamp = f"{dt.datetime.now(dt.timezone.utc):%H:%M:%S} +{time.monotonic() - self.start:5.1f}s"
        for i, text in enumerate(lines or ("",)):
            line = f"{stamp if i == 0 else '':<17} {step if i == 0 else '':<9} {text}"
            print(line, flush=True)
            self.lines.append(line)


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


def upload(sb: cere.Sandbox, root: Path, remote: str) -> tuple[list[str], list[str]]:
    files, held = to_upload(root)
    for p in files:
        sb.write_file(f"{remote}/{p.relative_to(root).as_posix()}", p.read_bytes())
    return [p.relative_to(root).as_posix() for p in files], held


def run(sb: cere.Sandbox, *cmd: str, timeout: int = 300) -> tuple[int, str, str]:
    p = sb.exec(*cmd, timeout=timeout)
    out, err = p.output()
    return p.wait(), out, err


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


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", nargs="?", default="", help="the task, written to /workspace/input.txt")
    ap.add_argument("--model", default="glm-5.3",
                    help="a chat model available on the gateway (GET https://inference-gateway.<domain>/api/v1/models)")
    args = ap.parse_args()
    trace = Trace()

    if missing := missing_secrets():
        sys.exit("The bucket has no secret " + ", ".join(missing) + ", which EGRESS names. Store it once: "
                 + "; ".join(how_to_store(n) for n in missing))

    sb = cere.Sandbox.create(
        image=IMAGE, cpu=0.5, memory=512, cpu_limit=1, memory_limit=1024,
        timeout=SANDBOX_TIMEOUT, idle_timeout=300, workdir="/workspace",
        egress=EGRESS,
        env={"OPENAI_BASE_URL": f"https://{GATEWAY}/openai/v1",
             "OPENAI_API_KEY": "placeholder",   # the egress proxy sets the real Authorization header
             "MODEL": args.model, "PYTHONUNBUFFERED": "1"},
        labels={"agent": AGENT_NAME},   # add others beside it: user=, run=, schedule=
        retain=cere.Retain([OUT], on="any", ttl_s=86400),
    )
    reason, outputs = "job failed", {}
    try:  # everything after create is inside the try: the sandbox is terminated whatever fails
        trace("sandbox", f"{sb.id} running on node {sb.node[:12]}", f"image {sb.image.ref}; {sb.resources}")
        trace("egress", *[f"allow {r.host} {','.join(r.methods)} {r.path_prefix or '/'}"
                          + (f"  + credential {r.credential} (added by the proxy)" if r.credential else "")
                          for r in EGRESS])
        files, held = upload(sb, AGENT_DIR, "/workspace/agent")
        sb.write_file("/workspace/input.txt", args.input)
        trace("upload", f"{len(files)} files: {', '.join(files)[:150]}",
              *([f"not uploaded (may hold a secret): {', '.join(held)}"] if held else []))

        installed = True
        if (AGENT_DIR / "requirements.txt").exists():
            t = time.monotonic()
            rc, out, err = run(sb, "pip", "install", "--no-cache-dir", "--disable-pip-version-check",
                               "--root-user-action=ignore", "--progress-bar=off", "-q",
                               "-r", "/workspace/agent/requirements.txt", timeout=600)
            if rc != 0:  # usually a missing egress rule: the proof below lists the refused requests
                trace("install", "pip install failed:", *err.strip().splitlines()[-10:])
                reason, installed = "job failed: pip install", False
            else:
                trace("install", f"requirements installed in {time.monotonic() - t:.1f} s")

        if installed:
            # Detached, and followed from byte offsets: a streamed exec's connection can drop while the agent is
            # silent (a long model call); this stream reconnects and misses nothing, and the agent runs on regardless.
            ex = sb.exec(*ENTRY, detach=True, timeout=AGENT_TIMEOUT, workdir="/workspace",
                         idempotency_key=f"{sb.id}:agent")
            rc, out_buf, err_buf = -1, "", ""
            for ev in ex.stream():
                if ev.type == "stdout":
                    out_buf += ev.data
                    while "\n" in out_buf:
                        line, out_buf = out_buf.split("\n", 1)
                        trace("agent", line.rstrip()[:200])
                elif ev.type == "stderr":
                    err_buf += ev.data
                elif ev.type == "exit":
                    rc = ev.exit_code if ev.exit_code is not None else -1
                    if ev.timed_out:
                        trace("agent", f"still running after {AGENT_TIMEOUT} s")
            if out_buf.strip():
                trace("agent", out_buf.rstrip()[:200])
            if rc != 0:
                trace("agent", f"exit code {rc}", *err_buf.strip().splitlines()[-10:])

            rc_ls, listing, _ = run(sb, "find", OUT, "-type", "f", "-print0")
            for path in sorted(p for p in listing.split("\0") if p) if rc_ls == 0 else []:
                outputs[path] = sb.read_file(path)
            trace("output", *[f"{k} ({len(v):,} bytes)" for k, v in outputs.items()] or ["nothing under " + OUT])
            reason = "job succeeded" if rc == 0 and outputs else f"job failed: exit code {rc}, {len(outputs)} outputs"
    finally:
        sb.terminate(reason=reason[:120])  # always; the reason becomes the sandbox's exit reason
    trace("end", f"{sb.status}: {sb.exit_reason}",
          *[f"retained {f.path} until {sb.retained_until}" for f in sb.retained])

    usage = wait_for_usage(sb)
    egress = cere.egress.summary(sb.id)
    denied = cere.egress_log(sb.id, decision="denied")
    trace("usage", f"billed {usage.get('billed_cpu_s', 0):.1f} CPU-s, {usage.get('billed_ram_gib_s', 0):.1f} GiB-s "
                   f"over {usage.get('wall_s', 0):.0f} s; peak {usage.get('cpu_peak', 0):.2f} vCPU, "
                   f"{usage.get('memory_peak_mib', 0):.0f} MiB")
    trace("egress", f"{egress['requests']} requests: {egress['allowed']} allowed, {egress['denied']} refused, "
                    f"{egress['error']} failed",
          *[f"{h['host']}: {h['requests']} ({h['denied']} refused)" for h in egress["by_host"]],
          *[f"credential {c['credential']} added to {c['requests']} requests" for c in egress["by_credential"]],
          *[f"refused {d['method']} {d['host']}{d.get('path') or ''}: {d.get('reason')}" for d in denied])

    out_dir = HERE / "runs" / sb.id
    out_dir.mkdir(parents=True, exist_ok=True)
    for path, data in outputs.items():  # keep the paths under OUT, so out/a/x.md and out/b/x.md both survive
        rel = Path(path).relative_to(OUT)
        if ".." in rel.parts:
            continue
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    (out_dir / "proof.json").write_text(json.dumps({
        "sandbox": sb.id, "node": sb.node, "image": sb.image.ref, "exit_reason": sb.exit_reason,
        "retained": [f.path for f in sb.retained], "usage": usage, "egress": egress,
        "denied": [{k: d.get(k) for k in ("method", "host", "path", "reason")} for d in denied],
    }, indent=2) + "\n")
    saved = [Path(p).relative_to(OUT).as_posix() for p in outputs] + ["proof.json", "trace.txt"]
    trace("saved", f"runs/{sb.id}/: {', '.join(saved)}")
    (out_dir / "trace.txt").write_text("\n".join(trace.lines) + "\n")
    return 0 if reason == "job succeeded" else 1


if __name__ == "__main__":
    sys.exit(main())
