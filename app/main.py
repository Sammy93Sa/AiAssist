import anthropic
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

MODEL = "claude-opus-5-5"
SYSTEM_PROMPT = "You are AiAssist, a helpful assistant. Answer clearly and concisely."

app = FastAPI(title="AiAssist")
_client: anthropic.Anthropic | None = None


def get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic()
    return _client


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(request: AskRequest) -> AskResponse:
    try:
        response = get_client().beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": request.question}],
        )
    except anthropic.AuthenticationError:
        raise HTTPException(status_code=500, detail="Claude API credentials are missing or invalid.")
    except TypeError as e:
        if "authentication" not in str(e):
            raise
        raise HTTPException(status_code=500, detail="Claude API credentials are missing or invalid.")
    except anthropic.RateLimitError:
        raise HTTPException(status_code=429, detail="Claude API rate limit reached. Try again later.")
    except anthropic.APIStatusError as e:
        raise HTTPException(status_code=502, detail=f"Claude API error ({e.status_code}).")
    except anthropic.APIConnectionError:
        raise HTTPException(status_code=503, detail="Could not reach the Claude API.")

    if response.stop_reason == "refusal":
        raise HTTPException(status_code=422, detail="Claude declined to answer this question.")

    answer = "".join(block.text for block in response.content if block.type == "text")
    return AskResponse(answer=answer)
