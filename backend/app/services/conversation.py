"""Conversation memory: the last few turns of a session, for follow-up questions.

Stored in the shared cache (memory by default, Redis when scaled out), never in
the API process, so any instance can answer any message of a session (stateless
API). Entries expire after a period of inactivity.
"""

import json
import re
from collections.abc import Sequence
from typing import Final

from pydantic import TypeAdapter, ValidationError

from app.core.exceptions import CacheError
from app.core.logging import get_logger
from app.domain.interfaces import Cache, Retriever
from app.domain.models import ConversationTurn, RetrievedFaq

logger = get_logger(__name__)

KEY_PREFIX: Final = "conv:v1"
TURN_TEXT_MAX_CHARS: Final = 500

# Words that point back to something said before ("how long does *it* take?").
_REFERRING_WORDS: Final = frozenset(
    {
        "it",
        "its",
        "it's",
        "that",
        "this",
        "these",
        "those",
        "they",
        "them",
        "their",
        "there",
        "same",
    }
)
# Openings that continue the previous question ("and to Canada?", "what about express?").
_CONTINUATIONS: Final = ("and ", "also ", "or ", "what about ", "how about ", "same for ")
# Long messages carry their own context; only short ones are treated as follow-ups.
FOLLOW_UP_MAX_WORDS: Final = 12
_WORDS: Final = re.compile(r"[a-z']+")

_TURNS = TypeAdapter(list[ConversationTurn])


def is_follow_up(message: str) -> bool:
    """Heuristic: a short message that refers back or continues the previous one."""
    text = " ".join(message.casefold().split())
    words = _WORDS.findall(text)
    if not words or len(words) > FOLLOW_UP_MAX_WORDS:
        return False
    return text.startswith(_CONTINUATIONS) or any(word in _REFERRING_WORDS for word in words)


def contextualize(message: str, history: Sequence[ConversationTurn]) -> str:
    """The text to search with: a follow-up is completed with the previous question.

    "how long does it take?" after "do you ship to Germany?" becomes
    "do you ship to Germany? how long does it take?", which retrieval can match.
    """
    if not history or not is_follow_up(message):
        return message
    return f"{history[-1].question} {message}"


def retrieve_in_context(
    retriever: Retriever,
    message: str,
    history: Sequence[ConversationTurn],
    k: int,
    margin: float,
) -> tuple[list[RetrievedFaq], bool]:
    """Search with the message alone and, for a follow-up, with the previous question too.

    The contextual results win only when they are clearly more confident
    (by ``margin``): adding the previous question can otherwise pull a new topic
    back to the old one ("how do I delete it?" after "how do I create an
    account?" must find *deleting*, not *creating*). Blocking: run in a thread.
    Returns the results and whether the context was used.
    """
    alone = retriever.retrieve(message, k)
    query = contextualize(message, history)
    if query == message:
        return alone, False
    in_context = retriever.retrieve(query, k)
    alone_best = alone[0].score if alone else 0.0
    if in_context and in_context[0].score >= alone_best + margin:
        return in_context, True
    return alone, False


class ConversationMemory:
    """The last ``max_turns`` exchanges of each session, with an idle expiry."""

    def __init__(
        self, store: Cache, max_turns: int, ttl_seconds: int, context_margin: float = 0.1
    ) -> None:
        self._store = store
        self._max_turns = max_turns
        self._ttl = ttl_seconds
        self.context_margin = context_margin

    @property
    def enabled(self) -> bool:
        """False when configured with zero turns."""
        return self._max_turns > 0

    async def recent(self, session_id: str | None) -> tuple[ConversationTurn, ...]:
        """Remembered turns, oldest first (empty if none, expired or unreadable)."""
        if not self.enabled or not session_id:
            return ()
        try:
            raw = await self._store.get(self._key(session_id))
            return tuple(_TURNS.validate_json(raw)) if raw else ()
        except (CacheError, ValidationError) as exc:
            # Losing memory degrades follow-ups; it must never break the chat.
            logger.warning("memory_read_failed", error_type=type(exc).__name__)
            return ()

    async def remember(self, session_id: str | None, turn: ConversationTurn) -> None:
        """Append a turn, keep the newest ``max_turns`` and refresh the expiry."""
        if not self.enabled or not session_id:
            return
        turns = [*await self.recent(session_id), _truncated(turn)][-self._max_turns :]
        payload = json.dumps([t.model_dump() for t in turns])
        try:
            await self._store.set(self._key(session_id), payload, self._ttl)
        except CacheError as exc:
            logger.warning("memory_write_failed", error_type=type(exc).__name__)

    @staticmethod
    def _key(session_id: str) -> str:
        return f"{KEY_PREFIX}:{session_id}"


def _truncated(turn: ConversationTurn) -> ConversationTurn:
    return ConversationTurn(
        question=turn.question[:TURN_TEXT_MAX_CHARS], answer=turn.answer[:TURN_TEXT_MAX_CHARS]
    )
