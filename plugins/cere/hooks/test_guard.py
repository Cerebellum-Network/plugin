"""Cases for guard_sandbox_secrets.py: python3 hooks/test_guard.py"""

import json
import subprocess
import sys
from pathlib import Path

GUARD = Path(__file__).with_name("guard_sandbox_secrets.py")
CASES = [
    # (name, tool, input, should deny)
    ("placeholder env", "Bash", {"command": "cere sandbox create --image python:3.12-slim --env OPENAI_API_KEY=placeholder -q"}, False),
    ("env from shell var", "Bash", {"command": "cere sandbox exec $ID --env OPENAI_API_KEY=$OPENAI_API_KEY -- python a.py"}, True),
    ("literal key in create", "Write", {"content": "import cere\nsb = cere.Sandbox.create(image='x', env={'OPENAI_API_KEY': 'sk-proj-abcdefghijklmnopqrstuvwxyz123'})"}, True),
    ("login token to sandbox", "Write", {"content": "import cere\ntok = cere.default_client().token\nsb = cere.Sandbox.create(image='x', env={'K': tok})"}, True),
    ("env dict from os.environ", "Edit", {"new_string": "sb = cere.Sandbox.create(image='x', env={'GITHUB_TOKEN': os.environ['GITHUB_TOKEN']})"}, True),
    ("sandbox secret from env", "Write", {"content": "import cere, os\nsb = cere.Sandbox.create(image='x', secrets=[cere.Secret.bearer('github', os.environ['GITHUB_TOKEN'], hosts=['api.github.com'])], egress=[cere.Allow('api.github.com', ['GET'], credential='github')], env={'OPENAI_API_KEY': 'placeholder'})"}, False),
    ("login token used locally", "Write", {"content": "import cere\nfrom openai import OpenAI\nc = OpenAI(api_key=cere.default_client().token)"}, False),
    ("not about cere", "Bash", {"command": "echo sk-abcdefghijklmnopqrstuvwxyz0123 > .env"}, False),
    ("secret set from stdin", "Bash", {"command": "printenv GITHUB_TOKEN | cere secret set github --header Authorization --host api.github.com --bearer-stdin"}, False),
    ("connect token in a file write", "Write", {"content": "# cere sandbox service\ncurl -H 'X-Sandbox-Token: sbxc_abcdefghijklmnopqrstuvwxyz012345' https://8000-sb-x.sbx"}, True),
]


def main() -> int:
    failed = 0
    for name, tool, data, deny in CASES:
        out = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"tool_name": tool, "tool_input": data}),
                             capture_output=True, text=True).stdout
        denied = bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
        ok = denied == deny
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {'deny' if denied else 'allow'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
