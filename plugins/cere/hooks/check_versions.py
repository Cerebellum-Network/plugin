"""SessionStart hook: say in one line when the cere CLI on PATH is too old, or a newer cere or plugin is out.

`cere version` runs on each start (a few milliseconds); the latest versions are fetched at most once a day (cached
in ~/.cache/cere-plugin/versions.json) with a 2 s budget. Silent when everything is current, when cere is not
installed, and on any error. Opt out with CERE_NO_UPDATE_CHECK=1. Standard library only.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

MIN_CERE = "0.1.18"   # the release the skills are written for
PYPI = "https://pypi.org/pypi/cere/json"
PLUGIN_MANIFEST = "https://raw.githubusercontent.com/Cerebellum-Network/plugin/master/plugins/cere/.claude-plugin/plugin.json"
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "cere-plugin" / "versions.json"
DAY = 24 * 3600


def parse(v: str | None) -> tuple | None:
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", v or "")
    return tuple(int(x) for x in m.groups()) if m else None


def older(a: str | None, b: str | None) -> bool:
    pa, pb = parse(a), parse(b)
    return bool(pa and pb and pa < pb)


def local_cere() -> tuple[str, str] | None:
    """(path, version) of the cere the user would run: the project's .venv first, then PATH."""
    venv = Path.cwd() / ".venv" / "bin" / "cere"
    exe = str(venv) if venv.exists() else shutil.which("cere")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "version"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"v?(\d+\.\d+\.\d+)", out)
    return (exe, m.group(1)) if m else None


def latest() -> dict:
    try:
        cache = json.loads(CACHE.read_text())
        if time.time() - cache.get("checked_at", 0) < DAY:
            return cache
    except (OSError, ValueError):
        cache = {}
    found = dict(cache)

    def get(key: str, url: str, pick) -> None:
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                found[key] = pick(json.load(r))
        except Exception:
            pass

    threads = [threading.Thread(target=get, args=("cere", PYPI, lambda d: d["info"]["version"]), daemon=True),
               threading.Thread(target=get, args=("plugin", PLUGIN_MANIFEST, lambda d: d["version"]), daemon=True)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(2.5)
    found["checked_at"] = time.time()
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        CACHE.write_text(json.dumps(found))
    except OSError:
        pass
    return found


def main() -> None:
    if os.environ.get("CERE_NO_UPDATE_CHECK"):
        return
    notes = []
    cli = local_cere()
    if cli and older(cli[1], MIN_CERE):
        notes.append(f"the cere CLI at {cli[0]} is {cli[1]}, older than {MIN_CERE} that the cere plugin needs "
                     f"(python3 -m venv .venv && .venv/bin/pip install -U cere)")
    news = latest()
    if cli and not notes and older(cli[1], news.get("cere")):
        notes.append(f"cere {news['cere']} is out (you have {cli[1]}: pip install -U cere)")
    root = Path(os.environ.get("CLAUDE_PLUGIN_ROOT") or Path(__file__).resolve().parent.parent)
    try:
        mine = json.loads((root / ".claude-plugin" / "plugin.json").read_text()).get("version")
    except (OSError, ValueError):
        mine = None
    if older(mine, news.get("plugin")):
        notes.append(f"cere plugin {news['plugin']} is out (you have {mine}: claude plugin update cere@cere)")
    if notes:
        line = "cere: " + "; ".join(notes)
        print(json.dumps({"systemMessage": line,
                          "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": line}}))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
