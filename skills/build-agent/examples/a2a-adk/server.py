"""Google ADK agent served over A2A on :8000. Model glm-5.3 through the Cere inference gateway (LiteLLM)."""
import asyncio
import os

os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")  # else LiteLLM GETs raw.githubusercontent.com at import (refused, ~10 s of retries)

import uvicorn
from google.adk.agents import Agent
from google.adk.a2a.utils.agent_card_builder import AgentCardBuilder
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.adk.models.lite_llm import LiteLlm

PORT = int(os.environ.get("PORT", "8000"))
PUBLIC_URL = os.environ.get("PUBLIC_URL", f"http://127.0.0.1:{PORT}")


def get_weather(city: str) -> dict:
    """Returns the current weather for a city."""
    return {"city": city, "temp_c": 21, "sky": "clear"}


root_agent = Agent(
    name="weather_agent",
    description="Answers weather questions with its get_weather tool.",
    instruction="Use the get_weather tool for any weather question, then answer in one sentence.",
    model=LiteLlm(
        model="openai/" + os.environ.get("MODEL", "glm-5.3"),
        api_base=os.environ["OPENAI_BASE_URL"],
        api_key=os.environ.get("OPENAI_API_KEY", "placeholder"),
        max_tokens=2048,
    ),
    tools=[get_weather],
)

# to_a2a(host=, port=) always prints host:port into the card ("...:443"); build the card ourselves to advertise PUBLIC_URL as is.
card = asyncio.run(AgentCardBuilder(agent=root_agent, rpc_url=PUBLIC_URL).build())
app = to_a2a(root_agent, agent_card=card)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=PORT)
