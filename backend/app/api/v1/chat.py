"""Chat endpoint: thin HTTP adapter over ``ChatService``."""

from fastapi import APIRouter

from app.api.deps import ChatServiceDep
from app.api.v1.schemas import ChatRequest, ChatResponseOut, ErrorResponse

router = APIRouter(tags=["chat"])


@router.post(
    "/chat",
    summary="Ask a question",
    responses={
        422: {"model": ErrorResponse, "description": "Invalid message"},
        429: {"model": ErrorResponse, "description": "Too many requests"},
        503: {"model": ErrorResponse, "description": "Still starting up"},
    },
)
async def chat(body: ChatRequest, service: ChatServiceDep) -> ChatResponseOut:
    """Return the best matching FAQ answer with its sources and confidence."""
    return ChatResponseOut.from_domain(await service.answer(body.message))
