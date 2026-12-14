"""ReAct agent (LangGraph) on the Cere inference gateway: reads /workspace/input.txt, writes /workspace/out/result.md."""
import os
from pathlib import Path

from langchain.agents import create_agent  # current replacement for langgraph.prebuilt.create_react_agent
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI


@tool
def word_count(text: str) -> int:
    """Count the words in a text."""
    return len(text.split())


if os.environ.get("USE_ANTHROPIC"):  # optional (m.text flattens Anthropic content blocks): the gateway's Anthropic-compatible route
    from langchain_anthropic import ChatAnthropic
    llm = ChatAnthropic(model=os.environ["MODEL"], base_url=os.environ["ANTHROPIC_BASE_URL"],
                        api_key="placeholder", max_tokens=2048)
else:
    llm = ChatOpenAI(model=os.environ["MODEL"], base_url=os.environ["OPENAI_BASE_URL"],
                     api_key=os.environ["OPENAI_API_KEY"], max_tokens=2048)  # reasoning model: >= 1024

graph = create_agent(llm, [word_count], system_prompt="Answer briefly. Use word_count for any counting.")

task = Path("/workspace/input.txt").read_text()
result = graph.invoke({"messages": [("user", task)]})
for m in result["messages"]:
    print(m.type, m.text[:200].replace("\n", " "),
          [c["name"] for c in getattr(m, "tool_calls", [])] or "")
Path("/workspace/out").mkdir(parents=True, exist_ok=True)
Path("/workspace/out/result.md").write_text(result["messages"][-1].text + "\n")
