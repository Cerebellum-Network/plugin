"""Cases for guard_sandbox_secrets.py: python3 hooks/test_guard.py

Each case is a PreToolUse event and whether the guard must refuse it. Keys below are fakes of the right shape.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "guard_sandbox_secrets.py"
TEMPLATES = HERE.parent / "skills" / "build-agent" / "templates"
OPENAI_KEY = "sk-proj-" + "abcdefghijklmnopqrstuvwxyz0123"
GITHUB_KEY = "ghp_" + "abcdefghijklmnopqrstuvwxyz0123456789"
CONNECT = "sbxc_" + "abcdefghijklmnopqrstuvwxyz012345"


def cases(project: Path) -> list:
    run_py = str(project / "run.py")
    agent_py = str(project / "agent" / "agent.py")
    other = str(project.parent / "plain" / "agent" / "agent.py")
    env_line = '             "MODEL": args.model, "PYTHONUNBUFFERED": "1"},'
    return [
        # (name, tool, input, should deny)
        # --- refused: the realistic leaks
        ("--env from a secret shell var", "Bash",
         {"command": "cere sandbox exec $ID --env OPENAI_API_KEY=$OPENAI_API_KEY -- python a.py"}, True),
        ("--env X=$SECRET under another name", "Bash",
         {"command": "cere sandbox exec $ID --env GH=$GITHUB_TOKEN -- python a.py"}, True),
        ("--env from a .env file", "Bash",
         {"command": "cere sandbox create --image python:3.12-slim --env \"KEY=$(cat .env)\" -q"}, True),
        ("sandbox put of .env", "Bash", {"command": "cere sandbox put $ID .env /workspace/.env"}, True),
        ("sandbox put of a key file", "Bash", {"command": "cere sandbox put $ID ./certs/client.pem /workspace/c.pem"}, True),
        ("printenv piped into a sandbox", "Bash",
         {"command": "printenv OPENAI_API_KEY | cere sandbox exec $ID --stdin -- sh -c 'cat > /workspace/key'"}, True),
        (".env piped into a sandbox", "Bash",
         {"command": "cat .env | cere sandbox exec $ID --stdin -- sh -c 'cat > /workspace/.env'"}, True),
        (".env redirected into a sandbox", "Bash", {"command": "cere sandbox exec $ID --stdin -- python - < .env"}, True),
        ("literal key in create", "Write",
         {"file_path": run_py, "content": f"import cere\nsb = cere.Sandbox.create(image='x', env={{'OPENAI_API_KEY': '{OPENAI_KEY}'}})"}, True),
        ("login token to sandbox", "Write",
         {"file_path": run_py, "content": "import cere\ntok = cere.default_client().token\nsb = cere.Sandbox.create(image='x', env={'K': tok})"}, True),
        ("env dict from os.environ", "Edit",
         {"file_path": run_py, "old_string": "x", "new_string": "sb = cere.Sandbox.create(image='x', env={'GITHUB_TOKEN': os.environ['GITHUB_TOKEN']})"}, True),
        ("env=dict(os.environ)", "Write",
         {"file_path": run_py, "content": "import cere, os\nsb = cere.Sandbox.create(image='x', env=dict(os.environ))"}, True),
        ("{**os.environ}", "Write",
         {"file_path": run_py, "content": "import cere, os\nsb = cere.Sandbox.create(image='x', env={**os.environ, 'MODEL': 'glm-5.3'})"}, True),
        ("variable holding a key into env", "Write",
         {"file_path": run_py, "content": "import cere, os\nkey = os.environ['OPENAI_API_KEY']\nsb = cere.Sandbox.create(image='x', env={'OPENAI_API_KEY': key})"}, True),
        ("variable holding a key into exec env", "Write",
         {"file_path": run_py, "content": "import cere, os\nsb = cere.Sandbox.from_id(ID)\ntoken = load()\nsb.exec('python', 'a.py', env={'GH_TOKEN': token})"}, True),
        ("edit of the driver's env line, judged from the file", "Edit",
         {"file_path": run_py, "old_string": env_line, "new_string": '             "OPENAI_API_KEY": os.environ["OPENAI_API_KEY"],\n' + env_line}, True),
        ("edit inside the driver's env dict, innocent-looking name", "Edit",
         {"file_path": run_py, "old_string": env_line, "new_string": '             "GH": os.environ["GITHUB_TOKEN"],\n' + env_line}, True),
        (".env contents written into a sandbox", "Write",
         {"file_path": run_py, "content": "import cere\nsb = cere.Sandbox.create(image='x')\nsb.write_file('/workspace/.env', open('.env').read())"}, True),
        ("a local secret written into a sandbox", "Edit",
         {"file_path": run_py, "old_string": "x", "new_string": "sb.write_file('/workspace/key', os.environ['OPENAI_API_KEY'])"}, True),
        ("literal key in an agent file (no cere in it)", "Write",
         {"file_path": agent_py, "content": f"from openai import OpenAI\nclient = OpenAI(api_key='{OPENAI_KEY}')\n"}, True),
        ("literal GitHub token edited into an agent file", "Edit",
         {"file_path": agent_py, "old_string": "x", "new_string": f"TOKEN = '{GITHUB_KEY}'"}, True),
        ("literal key echoed into agent/", "Bash", {"command": f"echo 'KEY={OPENAI_KEY}' >> agent/config.py"}, True),
        ("connect token in a file write", "Write",
         {"file_path": str(project / "call.sh"), "content": f"# cere sandbox service\ncurl -H 'X-Sandbox-Token: {CONNECT}' https://8000-sb-x.sbx"}, True),
        ("notebook cell with a key and a sandbox", "NotebookEdit",
         {"notebook_path": str(project / "n.ipynb"), "new_source": f"import cere\nsb = cere.Sandbox.create(image='x', env={{'OPENAI_API_KEY': '{OPENAI_KEY}'}})"}, True),
        # --- allowed: what the skills teach, and unrelated work
        ("placeholder env", "Bash",
         {"command": "cere sandbox create --image python:3.12-slim --env OPENAI_API_KEY=placeholder -q"}, False),
        ("harmless env values", "Bash",
         {"command": "cere sandbox exec $ID --env MAX_TOKENS=4096 --env PATH=$PATH --env MODEL=$MODEL --env TOKENIZERS_PARALLELISM=false -- python a.py"}, False),
        ("sandbox secret from env", "Write",
         {"file_path": run_py, "content": "import cere, os\nsb = cere.Sandbox.create(image='x', secrets=[cere.Secret.bearer('github', os.environ['GITHUB_TOKEN'], hosts=['api.github.com'])], egress=[cere.Allow('api.github.com', ['GET'], credential='github')], env={'OPENAI_API_KEY': 'placeholder'})"}, False),
        ("secrets file built in the driver", "Write",
         {"file_path": run_py, "content": "import cere, os, json\nspec = [{'name': 'github', 'header': 'Authorization', 'bearer': os.environ['GITHUB_TOKEN'], 'hosts': ['api.github.com']}]\nsb = cere.Sandbox.create(image='x')"}, False),
        ("placeholder through a constant", "Write",
         {"file_path": run_py, "content": "import cere\nAPI_KEY = 'placeholder'\nsb = cere.Sandbox.create(image='x', env={'OPENAI_API_KEY': API_KEY})"}, False),
        ("login token used locally", "Write",
         {"file_path": str(project / "local.py"), "content": "import cere\nfrom openai import OpenAI\nc = OpenAI(api_key=cere.default_client().token)"}, False),
        ("login token for the CLI in CI", "Bash", {"command": "CERE_TOKEN=$(cat token.txt) cere sandbox list --status running"}, False),
        ("not about cere", "Bash", {"command": f"echo {OPENAI_KEY} > .env"}, False),
        ("literal key in a project without a cere driver", "Write", {"file_path": other, "content": f"KEY = '{OPENAI_KEY}'"}, False),
        ("agent file reading its env", "Write",
         {"file_path": agent_py, "content": "import os\nfrom openai import OpenAI\nclient = OpenAI(api_key=os.environ['OPENAI_API_KEY'])\n"}, False),
        ("secret set from stdin", "Bash",
         {"command": "printenv GITHUB_TOKEN | cere secret set github --header Authorization --host api.github.com --bearer-stdin"}, False),
        ("sandbox secret rotated from stdin", "Bash",
         {"command": "printenv GITHUB_TOKEN | cere sandbox secret set $ID github --bearer-stdin"}, False),
        ("upload of code", "Bash", {"command": "cere sandbox put $ID agent.py /workspace/agent.py"}, False),
        ("the job template as shipped", "Write", {"file_path": run_py, "content": (TEMPLATES / "job" / "run.py").read_text()}, False),
        ("the service template as shipped", "Write",
         {"file_path": str(project / "serve.py"), "content": (TEMPLATES / "service" / "serve.py").read_text()}, False),
    ]


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "proj"
        (project / "agent").mkdir(parents=True)
        (project / "run.py").write_text((TEMPLATES / "job" / "run.py").read_text())
        (project / "agent" / "agent.py").write_text("x = 1\n")
        (Path(tmp) / "plain" / "agent").mkdir(parents=True)
        failed = 0
        for name, tool, data, deny in cases(project):
            out = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({"tool_name": tool, "tool_input": data}),
                                 capture_output=True, text=True, timeout=10).stdout
            denied = bool(out) and json.loads(out)["hookSpecificOutput"]["permissionDecision"] == "deny"
            ok = denied == deny
            failed += not ok
            why = json.loads(out)["hookSpecificOutput"]["permissionDecisionReason"].split("(", 1)[1].split(")")[0] if denied else ""
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {'deny' if denied else 'allow'}{(' - ' + why) if why and not ok else ''}")
    print(f"{'all passed' if not failed else f'{failed} failed'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
