"""A plain HTTP API (FastAPI) that answers questions with a model on Cere inference.

    GET  /health                      200 {"ok": true}
    POST /ask {"question": "..."}     200 {"answer": "...", "model": "...", "usage": {...}}

Settings from the environment the driver sets: OPENAI_BASE_URL (the gateway), OPENAI_API_KEY (a placeholder: the
egress proxy adds the real key), MODEL, PORT.
"""

import os

import uvicorn
from fastapi import FastAPI, HTTPException
from openai import AsyncOpenAI, APIStatusError
from pydantic import BaseModel

MODEL = os.environ.get("MODEL", "glm-5.3")
client = AsyncOpenAI(max_retries=5)  # reads OPENAI_BASE_URL and OPENAI_API_KEY; retries 429/5xx with backoff
app = FastAPI()


class Question(BaseModel):
    question: str


@app.get("/health")
async def health() -> dict:
    return {"ok": True}


@app.post("/ask")
async def ask(q: Question) -> dict:
    try:
        r = await client.chat.completions.create(
            model=MODEL, max_tokens=2048,  # a reasoning model: small budgets give empty answers
            messages=[{"role": "system", "content": "Answer in at most three sentences."},
                      {"role": "user", "content": q.question}])
    except APIStatusError as e:
        raise HTTPException(status_code=502, detail=f"model call failed: {e.status_code}") from e
    u = r.usage
    return {"answer": (r.choices[0].message.content or "").strip(), "model": MODEL,
            "usage": {"input_tokens": u.prompt_tokens, "output_tokens": u.completion_tokens} if u else {}}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))  # 0.0.0.0: the ingress reaches it
