"""Check the plugin's links: python3 scripts/check_links.py [--offline]

1. No link or path into a private repository or an internal system (PRIVATE below).
2. Every relative Markdown link points at a file in the repository.
3. Every concrete http(s) URL answers 200 without credentials, and every docs page the skills name
   (`https://docs.<domain>/...md` or a backticked `/path.md`) exists on the docs site of the network in
   skills/sandboxes/references/network.md. API endpoints that need a key are not fetched.

--offline skips step 3. Exits non-zero on any failure. Standard library only.
"""

from __future__ import annotations

import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NETWORK = ROOT / "skills/sandboxes/references/network.md"
TEXT = {".md", ".py", ".json", ".ts", ".html", ".js", ".txt", ".yml", ".yaml", ".toml"}
SKIP_FILES = {"package-lock.json"}
PRIVATE = re.compile(
    r"ddc-node|ddc-dac|company-memory-bank|memory-bank|notion\.so|docs\.google\.com|slack\.com/archives|"
    r"atlassian\.net|/Users/|\.cef-ai|dragon[12]-|internal\.cere|github\.com/cerebellum-network/(?!plugin\b)[\w.-]+",
    re.I)
URL = re.compile(r"https?://[^\s)\]>\"'`,|\\]+")
DOC_PATH = re.compile(r"`(/(?:sandboxes|inference|storage|reference|experimental|concepts|get-started|quickstart|index)"
                      r"(?:/[a-z0-9-]+)*\.md)`")
MD_LINK = re.compile(r"\]\(([^)\s]+)\)")
# Not fetched: placeholders, local addresses, regex text in shell snippets (`https://(api|…)`), this repository,
# endpoints that need a key, and the setup prompt (published with the developer docs; drop it from here once
# https://docs.<domain>/agent-setup.md answers 200).
NO_FETCH = re.compile(
    r"[<{$…]|://\(|\.\.\.|localhost|127\.0\.0\.1|0\.0\.0\.0|example\.(?:com|test)|\bsbx\b|/sb-|/agent-setup\.md|"
    r"github\.com/Cerebellum-Network/plugin|raw\.githubusercontent\.com/Cerebellum-Network/plugin|"
    r"agent-gateway|inference-gateway\.[^/]+/(?:openai|anthropic|api/v1/limits)|ddc-s3-gateway\.|"
    r"developer\.[^/]+/(?:cli|access-tokens)|registry\.npmjs\.org|pypi\.org/(?:simple|pypi)|files\.pythonhosted\.org|"
    r"api\.github\.com|api\.openai\.com|github\.com/o/r|github\.com/[\w-]+/[\w-]+\.git|mobile\.events")


def files() -> list[Path]:
    out = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if p.is_file() and p.suffix in TEXT and p.name not in SKIP_FILES and not {".git", "node_modules", "results",
                                                                                 "__pycache__"} & set(rel.parts):
            out.append(p)
    return sorted(out)


def domain() -> str:
    m = re.search(r"\| `<domain>` \(`CERE_DOMAIN`\) \| `([^`]+)` \|", NETWORK.read_text())
    if not m:
        sys.exit(f"cannot find the domain row in {NETWORK.relative_to(ROOT)}")
    return m.group(1)


def fetch(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "link-check/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return url, "" if r.status == 200 else f"answered {r.status}"
    except urllib.error.HTTPError as e:
        return url, f"answered {e.code}"
    except OSError as e:
        return url, f"failed: {e}"


def main() -> int:
    offline = "--offline" in sys.argv
    errors: list[str] = []
    urls: dict[str, str] = {}
    dom = domain()
    for p in files():
        rel = p.relative_to(ROOT).as_posix()
        if rel == "scripts/check_links.py":
            continue
        text = p.read_text(errors="replace")
        for n, line in enumerate(text.splitlines(), 1):
            if PRIVATE.search(line):
                errors.append(f"{rel}:{n}: private or internal reference: {PRIVATE.search(line).group(0)}")
            for u in URL.findall(line):
                u = u.rstrip(".:;")
                if u.startswith("https://docs.<domain>"):
                    u = u.replace("<domain>", dom)
                if not NO_FETCH.search(u):
                    urls.setdefault(u, f"{rel}:{n}")
            if p.suffix == ".md":
                for path in DOC_PATH.findall(line):
                    urls.setdefault(f"https://docs.{dom}{path}", f"{rel}:{n}")
                for target in MD_LINK.findall(line):
                    if re.match(r"[a-z]+:|#", target):
                        continue
                    if not (p.parent / target.split("#")[0]).exists():
                        errors.append(f"{rel}:{n}: broken relative link {target}")
    if not offline:
        with ThreadPoolExecutor(8) as pool:
            for url, problem in pool.map(fetch, sorted(urls)):
                if problem:
                    errors.append(f"{urls[url]}: {url} {problem}")
    for e in errors:
        print(e)
    print(f"{len(urls)} URLs{' (not fetched)' if offline else ''}, {len(errors)} problems")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
