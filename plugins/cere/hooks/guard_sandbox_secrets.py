"""PreToolUse hook: refuse a Bash command or a file edit that would put a real credential into a Cere sandbox.

On Cere the egress proxy adds credentials to a sandbox's requests; code in the sandbox holds a placeholder. This
hook catches common ways a key could reach a sandbox. It is a guard rail, not a guarantee.

What it looks at:
  - Bash: the command, when it runs the cere CLI on a sandbox or Python that uses cere.Sandbox.
  - Write, Edit, MultiEdit, NotebookEdit: the new text, judged with the whole file around it. A file is "about
    sandboxes" when the file on disk or the new text uses the cere CLI or SDK on a sandbox. A file under an agent/
    folder whose project has a cere driver (run.py or serve.py importing cere) is uploaded into the sandbox, so a key
    literal there is refused too.

What it refuses:
  - a literal API key or token (OpenAI, Anthropic, GitHub, Slack, AWS, Google, Hugging Face, a connect token);
  - the cere login token read into code that creates or writes to a sandbox;
  - an environment variable for a sandbox whose name looks secret (KEY, TOKEN, SECRET, ...) and whose value is not
    a placeholder, or whose value reads a secret-named variable ($GITHUB_TOKEN, os.environ["X_KEY"], a variable
    named like a key);
  - the whole local environment passed to a sandbox (env=dict(os.environ), {**os.environ}, os.environ.copy());
  - a secret-like file (.env, .env.*, *.pem, *.key, secrets*.json, .npmrc, .netrc, id_rsa) uploaded with
    `cere sandbox put`, piped into `cere sandbox exec`, or read into sb.write_file();
  - `printenv SECRET` or `echo $SECRET` piped into a sandbox.
Standard library only, Python 3.8+; any error in the hook lets the call through.
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import List

LITERALS = [
    (r"sk-ant-[A-Za-z0-9_-]{20,}", "an Anthropic API key"),
    (r"(?<![A-Za-z0-9_-])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}", "an OpenAI-style API key"),
    (r"ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gh[ousr]_[A-Za-z0-9]{30,}", "a GitHub token"),
    (r"xox[abposr]-[A-Za-z0-9-]{10,}", "a Slack token"),
    (r"(?<![A-Z0-9])(?:AKIA|ASIA)[0-9A-Z]{16}(?![A-Z0-9])", "an AWS access key"),
    (r"AIza[0-9A-Za-z_-]{35}", "a Google API key"),
    (r"(?<![A-Za-z0-9])hf_[A-Za-z0-9]{30,}", "a Hugging Face token"),
    (r"sbxc_[A-Za-z0-9._-]{20,}", "a sandbox connect token"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "a private key"),
]
SECRET_WORD = r"(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|PASS|CREDENTIAL|CREDS|PAT|AUTH)"
SECRET_NAME_RE = re.compile(r"(?:^|_)" + SECRET_WORD + r"(?:S?_|S?$)|APIKEY|TOKEN|SECRET|PASSW")
PLACEHOLDER = re.compile(r"^['\"]?(placeholder[\w-]*|cere:[a-z0-9-]+|dummy|unused|none|x|-)?['\"]?$", re.I)
HARMLESS = re.compile(r"^['\"]?(?:\d+(?:\.\d+)?|true|false|yes|no|on|off)['\"]?$", re.I)
SECRET_FILE = (r"(?:[\w./~-]*/)?(?:\.env(?:\.[\w.-]+)?|[\w.-]+\.(?:env|pem|key|p12|pfx)|"
               r"(?:secrets?|credentials?)[\w.-]*\.json|\.npmrc|\.netrc|\.pypirc|id_rsa|id_ed25519)")

# Text that acts on a sandbox.
CLI_SANDBOX = re.compile(r"\bcere\s+(?:--json\s+)?(?:sb|sandbox)\b")
TOWARD_SANDBOX = re.compile(r"Sandbox\.create\(|\.write_file\(|\.exec\(|cere\s+(?:sb|sandbox)\s+(?:create|exec|put)")
LOGIN_TOKEN = re.compile(r"default_client\(\)\.token|cere/config\.json")
WRITES_AGENT_DIR = re.compile(r"(?:>>?|\btee\s+(?:-a\s+)?|\bcp\s+\S+\s+)\s*['\"]?(?:\./)?(?:[\w.-]+/)*agent/")

# Environment for a sandbox.
CLI_ENV = re.compile(r"--env[= ]+['\"]?([A-Za-z_][A-Za-z0-9_]*)=((?:\$\([^)]*\)|[^\s'\"])*)")
PY_PAIR = re.compile(r"['\"]([A-Za-z_][A-Za-z0-9_]*)['\"]\s*:\s*([^,}\n]+)")
PY_ENV_BLOCK = re.compile(r"\benv\s*=\s*(?:dict\()?\{([^{}]*)\}?", re.S)
WHOLE_ENV = re.compile(r"\benv\s*=\s*(?:dict\(\s*)?os\.environ\b(?!\s*\[)|\{\s*\*\*\s*os\.environ\b|os\.environ\.copy\(\)")
VAR_REFS = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)|environ\s*\[\s*['\"]([A-Za-z_]\w*)['\"]|"
                      r"(?:getenv|environ\.get)\(\s*['\"]([A-Za-z_]\w*)['\"]")
READS_FILE = re.compile(r"\bopen\(|read_text\(|read_bytes\(|\$\(\s*(?:cat|<)\s")

# Secret files and values moved into a sandbox.
PUT_SECRET_FILE = re.compile(r"\bcere\s+(?:sb|sandbox)\s+put\s+\S+\s+['\"]?" + SECRET_FILE + r"['\"]?(?:\s|$)")
PIPE_SOURCE = re.compile(r"\bcat\s+['\"]?" + SECRET_FILE + r"\b|\bprintenv\s+(\w+)|\becho\s+[^|]*?\$\{?(\w+)")
PIPE_INTO_SANDBOX = re.compile(r"([^|;&\n]*)\|\s*cere\s+(?:sb|sandbox)\s+exec\b")
REDIRECT_INTO_SANDBOX = re.compile(r"\bcere\s+(?:sb|sandbox)\s+exec\b[^;&|\n]*<\s*['\"]?" + SECRET_FILE + r"\b")
WRITE_FILE_CALL = re.compile(r"\.write_file\(([^\n]*)")
OPEN_SECRET_FILE = re.compile(r"(?:open|Path)\(\s*['\"]" + SECRET_FILE + r"['\"]")


def is_secret_name(name: str) -> bool:
    return bool(SECRET_NAME_RE.search(name.upper()))


def refs_secret(value: str) -> bool:
    """VALUE reads a secret-named variable: $GITHUB_TOKEN, os.environ["X_KEY"], os.getenv("X_TOKEN")."""
    return any(is_secret_name(next(g for g in m.groups() if g)) for m in VAR_REFS.finditer(value))


def placeholder_vars(text: str) -> set:
    """Variables assigned a placeholder string in this text (API_KEY = "placeholder")."""
    return {m.group(1) for m in re.finditer(r"^\s*([A-Za-z_]\w*)\s*=\s*(['\"][^'\"\n]*['\"])\s*(?:#.*)?$", text, re.M)
            if PLACEHOLDER.match(m.group(2))}


def env_value_reason(name: str, value: str, safe_vars: set) -> str:
    """Why a sandbox environment entry NAME=VALUE leaks a secret, or ''."""
    value = value.strip()
    if refs_secret(value):
        return f"it sets {name} in a sandbox's environment from a secret on this machine"
    if READS_FILE.search(value) and (is_secret_name(name) or re.search(SECRET_FILE, value)):
        return f"it sets {name} in a sandbox's environment from a local file"
    if not is_secret_name(name) or PLACEHOLDER.match(value) or HARMLESS.match(value):
        return ""
    if re.fullmatch(r"[A-Za-z_]\w*", value) and value in safe_vars:
        return ""
    if value[:1] in "'\"":
        return f"it sets {name} in a sandbox's environment to a literal value"
    return f"it sets {name} in a sandbox's environment to a value from this machine ({value[:40]})"


def reasons(new: str, about: bool, uploaded: bool, context: str = "", in_env_block: bool = False) -> List[str]:
    """Reasons to refuse NEW text. ABOUT: it or its file acts on sandboxes. UPLOADED: its file goes into a sandbox.
    CONTEXT: the rest of the file. IN_ENV_BLOCK: NEW is an edit inside an env={...} of the file."""
    found: List[str] = []

    def add(why: str) -> None:
        if why and why not in found:
            found.append(why)

    if about or uploaded:
        for pattern, what in LITERALS:
            if re.search(pattern, new):
                add(f"it contains {what}")
    if not about:
        return found
    if LOGIN_TOKEN.search(new) and TOWARD_SANDBOX.search(new + "\n" + context):
        add("it reads the cere login token in code that creates or writes to a sandbox")
    safe = placeholder_vars(context + "\n" + new)
    for name, value in CLI_ENV.findall(new):
        add(env_value_reason(name, value, safe))
    env_blocks = PY_ENV_BLOCK.findall(new) + ([new] if in_env_block else [])
    for block in env_blocks:  # inside env={...}: any name
        for name, value in PY_PAIR.findall(block):
            add(env_value_reason(name, value, safe))
    for name, value in PY_PAIR.findall(new):  # anywhere: a secret-like name given a local secret
        if is_secret_name(name) and (refs_secret(value) or READS_FILE.search(value)):
            add(env_value_reason(name, value, safe))
    if WHOLE_ENV.search(new):
        add("it passes this machine's whole environment, with every key in it, to a sandbox")
    if PUT_SECRET_FILE.search(new):
        add("it uploads a secret file (.env, a key or a credentials file) into a sandbox")
    for m in PIPE_INTO_SANDBOX.finditer(new):
        for src in PIPE_SOURCE.finditer(m.group(1)):
            names = [g for g in src.groups() if g]
            if not names or any(is_secret_name(n) for n in names):
                add("it pipes a secret or a secret file into a sandbox")
    if REDIRECT_INTO_SANDBOX.search(new):
        add("it feeds a secret file into a sandbox")
    for m in WRITE_FILE_CALL.finditer(new):
        if OPEN_SECRET_FILE.search(m.group(1)) or refs_secret(m.group(1)):
            add("it writes a secret file or a local secret into a sandbox")
    return found


def about_sandboxes(text: str) -> bool:
    if CLI_SANDBOX.search(text):
        return True
    return bool(re.search(r"\bcere\b", text)) and bool(re.search(r"\bSandbox\b", text))


def read(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(2_000_000)
    except OSError:
        return ""


def uploaded_to_sandbox(path: str) -> bool:
    """True for a file under an agent/ folder whose project has a cere driver (run.py or serve.py) next to it."""
    parts = os.path.abspath(path).split(os.sep)
    for i in range(len(parts) - 2, 0, -1):
        if parts[i] == "agent":
            project = os.sep.join(parts[:i]) or os.sep
            for driver in ("run.py", "serve.py"):
                if re.search(r"^\s*(?:import|from) cere\b", read(os.path.join(project, driver)), re.M):
                    return True
    return False


def inside_env_block(on_disk: str, old: str) -> bool:
    """True when OLD sits inside an env={...} or env=dict(...) of the file."""
    pos = on_disk.find(old) if old else -1
    if pos < 0:
        return False
    head = on_disk[max(0, pos - 2000):pos]
    starts = [m.end() for m in re.finditer(r"\benv\s*=\s*(?:dict\()?\{", head)]
    return bool(starts) and head[starts[-1]:].count("{") >= head[starts[-1]:].count("}")


def judge(tool: str, data: dict) -> List[str]:
    if tool == "Bash":
        cmd = data.get("command", "")
        return reasons(cmd, about_sandboxes(cmd), bool(WRITES_AGENT_DIR.search(cmd)))
    in_env = False
    if tool == "Write":
        path, new = data.get("file_path", ""), data.get("content", "")
    elif tool == "Edit":
        path, new = data.get("file_path", ""), data.get("new_string", "")
    elif tool == "MultiEdit":
        path, new = data.get("file_path", ""), "\n".join(e.get("new_string", "") for e in data.get("edits") or [])
    elif tool == "NotebookEdit":
        path, new = data.get("notebook_path", ""), data.get("new_source", "")
    else:
        return []
    on_disk = read(path) if path and tool != "Write" else ""
    if tool == "Edit":
        in_env = inside_env_block(on_disk, data.get("old_string", ""))
    elif tool == "MultiEdit":
        in_env = any(inside_env_block(on_disk, e.get("old_string", "")) for e in data.get("edits") or [])
    about = about_sandboxes(new) or about_sandboxes(on_disk)
    return reasons(new, about, bool(path) and uploaded_to_sandbox(path), on_disk, in_env)


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    found = judge(event.get("tool_name", ""), event.get("tool_input") or {})
    if not found:
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": (
            "cere plugin: this would put a real credential into a Cere sandbox (" + "; ".join(found) + "). "
            "Store it as a secret bound to its host (printenv X | cere secret set NAME --header Authorization "
            "--host HOST --bearer-stdin, or secrets=[cere.Secret.bearer(...)] in the driver), name it in an egress "
            "rule (credential=NAME), and give the sandbox a placeholder such as OPENAI_API_KEY=placeholder. The model "
            "key is the bucket secret ddc-inference (cere secret set ddc-inference --from-login). A key for a local "
            "run stays in your shell's environment, never in a file under agent/."),
    }}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # never block on a bug in the guard
        pass
