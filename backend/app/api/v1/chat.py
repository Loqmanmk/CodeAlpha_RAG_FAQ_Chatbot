"""Chat endpoints: thin HTTP adapters over ``ChatService``."""

import json
from collections.abc import AsyncIterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import ChatServiceDep
from app.api.v1.schemas import ChatRequest, ChatResponseOut, ErrorResponse
from app.core.logging import get_logger
from app.domain.models import AnswerDelta
from app.services.chat_service import ChatService

router = APIRouter(tags=["chat"])
logger = get_logger(__name__)

CHAT_ERRORS: dict[int | str, dict[str, object]] = {
    422: {"model": ErrorResponse, "description": "Invalid message"},
    429: {"model": ErrorResponse, "description": "Too many requests"},
    503: {"model": ErrorResponse, "description": "Still starting up"},
}
STREAM_HEADERS = {
    "Cache-Control": "no-cache",
    "X-Accel-Buffering": "no",  # tell reverse proxies not to buffer the stream
}
STREAM_ERROR = {
    "error": {
        "code": "internal_error",
        "message": "Something went wrong on our side. Please try again.",
    }
}


@router.post("/chat", summary="Ask a question", responses=CHAT_ERRORS)
async def chat(body: ChatRequest, service: ChatServiceDep) -> ChatResponseOut:
    """Return the best answer with its sources and confidence, in one response."""
    return ChatResponseOut.from_domain(await service.answer(body.message, body.session_id))


@router.post(
    "/chat/stream",
    summary="Ask a question, streamed (server-sent events)",
    response_class=StreamingResponse,
    responses={
        **CHAT_ERRORS,
        200: {
            "content": {"text/event-stream": {}},
            "description": (
                "`token` events carry `{text}` pieces while a RAG answer is written; one final "
                "`done` event carries the complete reply (same shape as POST /chat), which "
                "replaces the streamed text; `error` carries `{error: {code, message}}`."
            ),
        },
    },
)
async def chat_stream(body: ChatRequest, service: ChatServiceDep) -> StreamingResponse:
    """Stream the answer token by token (RAG mode); extractive answers arrive in one `done`."""
    return StreamingResponse(
        _events(service, body.message, body.session_id),
        media_type="text/event-stream",
        headers=STREAM_HEADERS,
    )


def sse(event: str, data: object) -> str:
    """One server-sent event. JSON never contains raw newlines, so one data line suffices."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _events(service: ChatService, message: str, session_id: str | None) -> AsyncIterator[str]:
    try:
        async for event in service.stream(message, session_id):
            if isinstance(event, AnswerDelta):
                yield sse("token", {"text": event.text})
            else:
                yield sse(
                    "done", ChatResponseOut.from_domain(event.response).model_dump(mode="json")
                )
    except Exception:
        # Headers are already sent, so the global handlers can't run: report in-band.
        logger.exception("chat_stream_failed")
        yield sse("error", STREAM_ERROR)
