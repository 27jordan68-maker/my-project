import os
import httpx
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Researcher Agent")


class ResearchRequest(BaseModel):
    topic: str


async def call_llm(system_prompt: str, user_prompt: str) -> str | None:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    base_url = os.getenv("OPENAI_BASE_URL", "https://openai.com")
    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{base_url}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            },
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]


@app.get("/health")
async def health():
    return {"status": "ok", "service": "researcher_agent"}


@app.post("/research")
async def research(payload: ResearchRequest):
    system_prompt = "Ты агент-исследователь. Выдели 3 коротких факта по теме."
    llm_answer = await call_llm(system_prompt, payload.topic)
    if llm_answer:
        return {"agent": "researcher", "topic": payload.topic, "notes": llm_answer}

    notes = (
        f"1. Определение: базовые понятия темы «{payload.topic}».\n"
        f"2. Практика: типовые сценарии применения «{payload.topic}».\n"
        f"3. Ограничения: частые ошибки при работе с «{payload.topic}»."
    )
    return {"agent": "researcher", "topic": payload.topic, "notes": notes}
