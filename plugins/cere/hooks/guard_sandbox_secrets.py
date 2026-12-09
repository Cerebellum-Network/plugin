"""PreToolUse hook: refuse a Bash command or a file write that would put a real credential into a Cere sandbox.

On Cere the egress proxy adds credentials to a sandbox's requests; code in the sandbox holds a placeholder. This
hook only looks at text that is about Cere sandboxes (it mentions the cere CLI or SDK and a sandbox), and refuses:
  - a literal API key or token (OpenAI, Anthropic, GitHub, Slack, AWS, Google, a connect token);
  - the cere login token read into code that creates or writes to a sandbox;
  - a secret-named environment variable given a value other than a placeholder (--env X_KEY=..., env={"X_TOKEN": os.environ[...]}).
Standard library only; any error lets the call through.
"""

import json
import re
import sys

LITERALS = [
    (r"sk-ant-[A-Za-z0-9_-]{20,}", "an Anthropic API key"),
    (r"(?<![A-Za-z0-9])sk-(?:proj-)?[A-Za-z0-9_-]{20,}", "an OpenAI-style API key"),
    (r"ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|gh[ousr]_[A-Za-z0-9]{30,}", "a GitHub token"),
    (r"xox[abposr]-[A-Za-z0-9-]{10,}", "a Slack token"),
    (r"(?<![A-Z0-9])AKIA[0-9A-Z]{16}(?![A-Z0-9])", "an AWS access key"),
    (r"AIza[0-9A-Za-z_-]{35}", "a Google API key"),
    (r"sbxc_[A-Za-z0-9._-]{20,}", "a sandbox connect token"),
]
LOGIN_TOKEN = re.compile(r"default_client\(\)\.token|cere/config\.json|CERE_TOKEN")
TOWARD_SANDBOX = re.compile(r"Sandbox\.create\(|\.write_file\(|\.exec\(|cere\s+(sb|sandbox)\s+(create|exec|put)")
SECRET_NAME = r"[A-Z0-9_]*(?:KEY|TOKEN|SECRET|PASSWORD|PASSWD|CREDENTIAL)[A-Z0-9_]*"
PLACEHOLDER = re.compile(r"^['\"]?(placeholder[\w-]*|cere:[a-z0-9-]+|dummy|unused|none|x|-)?['\"]?$", re.I)
CLI_ENV = re.compile(r"--env[= ]+['\"]?(" + SECRET_NAME + r")=([^\s'\"]*)")
PY_ENV = re.compile(r"['\"](" + SECRET_NAME + r")['\"]\s*:\s*(os\.environ|os\.getenv|getpass|cere\.default_client|open\()")


def about_sandboxes(text: str) -> bool:
    return bool(re.search(r"\bcere\b", text)) and bool(re.search(r"sandbox|Sandbox|\bsb\b", text))


def reasons(text: str) -> list[str]:
    if not about_sandboxes(text):
        return []
    found = [f"it contains {what}" for pattern, what in LITERALS if re.search(pattern, text)]
    if LOGIN_TOKEN.search(text) and TOWARD_SANDBOX.search(text):
        found.append("it reads the cere login token in code that creates or writes to a sandbox")
    for name, value in CLI_ENV.findall(text):
        if not PLACEHOLDER.match(value):
            found.append(f"it sets {name} in a sandbox's environment to a real value")
    for name, _ in PY_ENV.findall(text):
        found.append(f"it puts {name} from the local environment into a sandbox's env")
    return found


def main() -> None:
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    tool, data = event.get("tool_name", ""), event.get("tool_input") or {}
    if tool == "Bash":
        text = data.get("command", "")
    elif tool == "Write":
        text = data.get("content", "")
    elif tool == "Edit":
        text = data.get("new_string", "")
    elif tool == "MultiEdit":
        text = "\n".join(e.get("new_string", "") for e in data.get("edits") or [])
    else:
        return
    found = reasons(text)
    if not found:
        return
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": (
            "cere plugin: this would put a real credential into a Cere sandbox (" + "; ".join(found) + "). "
            "Store it as a secret bound to its host (cere secret set NAME --header Authorization --host HOST "
            "--bearer-stdin, or secrets=[cere.Secret.bearer(...)] in the driver), name it in an egress rule "
            "(credential=NAME), and give the sandbox a placeholder such as OPENAI_API_KEY=placeholder. "
            "The model key is the bucket secret ddc-inference (cere secret set ddc-inference --from-login)."),
    }}))


if __name__ == "__main__":
    try:
        main()
    except Exception:  # never block on a bug in the guard
        pass
