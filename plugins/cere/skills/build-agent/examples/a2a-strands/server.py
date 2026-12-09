"""AWS Strands agent served over A2A on :9000. Model glm-5.3 through the Cere inference gateway (OpenAI-compatible)."""
import os

from strands import Agent, tool
from strands.models.openai import OpenAIModel
from strands.multiagent.a2a import A2AServer

PORT = int(os.environ.get("PORT", "9000"))
PUBLIC_URL = os.environ.get("PUBLIC_URL", f"http://127.0.0.1:{PORT}")


@tool
def get_weather(city: str) -> dict:
    """Returns the current weather for a city."""
    return {"city": city, "temp_c": 21, "sky": "clear"}


agent = Agent(
    name="weather_agent",
    description="Answers weather questions with its get_weather tool.",
    system_prompt="Use the get_weather tool for any weather question, then answer in one sentence.",
    model=OpenAIModel(
        client_args={"base_url": os.environ["OPENAI_BASE_URL"], "api_key": os.environ.get("OPENAI_API_KEY", "placeholder")},
        model_id=os.environ.get("MODEL", "glm-5.3"),
        params={"max_tokens": 2048},
    ),
    tools=[get_weather],
)

if __name__ == "__main__":
    A2AServer(agent=agent, host="0.0.0.0", port=PORT, http_url=PUBLIC_URL, enable_a2a_compliant_streaming=True).serve()
