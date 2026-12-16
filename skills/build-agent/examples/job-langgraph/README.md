# LangGraph job

A LangGraph agent (`create_agent`) with one tool; it answers the input and writes `/workspace/out/result.md`.

Put `agent.py` and `requirements.txt` in `agent/`, then run the job driver:

```sh
cp ../../templates/job/run.py .    # then set AGENT_NAME = "job-langgraph"
python run.py "How many words are in 'the quick brown fox'?"
```

The answer and the proof land in `runs/<sandbox id>/`. For the gateway's Anthropic-compatible route
(`USE_ANTHROPIC=1`), add to `run.py`: `"ANTHROPIC_BASE_URL": f"https://{GATEWAY}/anthropic"` and
`"USE_ANTHROPIC": "1"` in `env`, and `cere.Allow(GATEWAY, ["POST"], path_prefix="/anthropic", credential=CREDENTIAL)`
in `EGRESS`.
