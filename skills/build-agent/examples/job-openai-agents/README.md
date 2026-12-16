# OpenAI Agents SDK job

A tool-using agent (`openai-agents==0.26.0`) that reviews a text, measures it with a local tool and writes
`out/report.md`. It reaches no host but the inference gateway.

Run it with the job driver:

```sh
cp ../../templates/job/run.py .    # then set AGENT_NAME = "job-openai-agents"
python run.py "Paste the text to review here."
```

The report, `run.json` (model calls and tokens) and the proof land in `runs/<sandbox id>/`. The sandbox ends by
itself. To add a web tool, allow its host in `EGRESS` in `run.py`, as narrow as it needs, for example
`cere.Allow("en.wikipedia.org", ["GET"], path_prefix="/w/api.php")`.
