"""Margdarshak: the streaming AI guide for students.

- Real AI when ANTHROPIC_API_KEY is set (key stays on the server, never in the browser).
- Works offline without a key (keyword search over the catalogue) so demos never break.
"""
import json
import logging
import os
import time
from collections import defaultdict, deque
from functools import lru_cache
from typing import Iterator, List, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app import campus_store as store

try:  # optional: lets you keep the key in a .env file
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

log = logging.getLogger("app.assistant")
router = APIRouter(prefix="/assistant", tags=["assistant"])

MODEL = os.getenv("ASSISTANT_MODEL", "claude-sonnet-5-5")
MAX_TURNS = 20


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., max_length=4000)


class ChatIn(BaseModel):
    messages: List[Turn]


# ---------- guard rail: stop one browser from burning your API budget ----------
_calls: "defaultdict[str, deque]" = defaultdict(deque)


def _throttle(key: str, limit: int = 15, window: int = 60) -> None:
    now = time.monotonic()
    q = _calls[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Easy there. Please wait a few seconds before asking again.")
    q.append(now)


# ---------- the guide's brain ----------
def _system_prompt() -> str:
    catalogue = "\n".join(
        f"- {d['id']}: {d['title']} ({d['category']}): {d['description']}" for d in store.all_documents()
    )
    return f"""You are Margdarshak (it means "guide"), the friendly AI guide inside the YCCE Student Development portal, Nagpur.
You help students with documents, study planning, skills, internships, goal setting and campus life.

Style:
- Warm, clear and brief (under 120 words unless asked for more).
- Plain text only. No markdown, no asterisks. Use short lines starting with "-" for lists.

Documents:
- When a catalogue document would help, write its tag exactly like [[doc:ID]] on its own line. Never invent tags.
- Official certificates (bonafide, NOC, transcript, ID reissue) are not downloadable files. Tell the student to use "Request an official document" in the Document Vault.

Honesty:
- You do not know dates, fees, rules or deadlines unless they appear below. Never guess them.
  Say you are not sure and point to the relevant office or document.
- If a student sounds distressed or unsafe, respond with care, encourage them to talk to the college counsellor,
  a trusted faculty mentor or someone close, and mention 112 for emergencies in India.

Document catalogue:
{catalogue}"""


@lru_cache(maxsize=1)
def _client():
    import anthropic  # imported lazily so the app still starts without the package
    return anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment


def _llm_stream(turns: list) -> Iterator[str]:
    with _client().messages.stream(model=MODEL, max_tokens=700, system=_system_prompt(), messages=turns) as stream:
        for text in stream.text_stream:
            yield text


def _offline_stream(question: str) -> Iterator[str]:
    hits = store.search_documents(question, limit=3, require_match=True)
    if hits:
        reply = ("My AI brain is switched off on this server, but these documents look relevant:\n"
                 + "\n".join(f"[[doc:{h['id']}]]" for h in hits))
    else:
        reply = ("My AI brain is switched off on this server and I found no matching document. "
                 "Try the Document Vault search, or request an official paper from the office.")
    for word in reply.split(" "):
        yield word + " "
        time.sleep(0.015)


def _sse(source: Iterator[str]) -> Iterator[str]:
    """Wrap text chunks as Server-Sent Events: 'data: {...}' + blank line."""
    try:
        for chunk in source:
            yield f"data: {json.dumps({'t': chunk})}\n\n"
    except Exception:  # never leak internals to the browser
        log.exception("assistant stream failed")
        yield f"data: {json.dumps({'error': 'The guide lost its way. Please try again in a moment.'})}\n\n"
    yield "data: [DONE]\n\n"


@router.get("/status")
def status():
    return {"mode": "ai" if os.getenv("ANTHROPIC_API_KEY") else "offline"}


@router.post("/chat")
def chat(body: ChatIn, request: Request):
    _throttle(request.client.host if request.client else "anon")
    turns = [{"role": t.role, "content": t.content.strip()}
             for t in body.messages[-MAX_TURNS:] if t.content.strip()]
    while turns and turns[0]["role"] != "user":  # the API wants a user message first
        turns.pop(0)
    if not turns or turns[-1]["role"] != "user":
        raise HTTPException(422, "The last message must come from the student.")
    source = _llm_stream(turns) if os.getenv("ANTHROPIC_API_KEY") else _offline_stream(turns[-1]["content"])
    return StreamingResponse(
        _sse(source), media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
