# 7. Conversation memory and answer feedback

- **Status:** Accepted
- **Date:** 2026-12-08

## Context

Users ask follow-ups ("how long is it valid?" after asking about gift cards). On its own such a message is ambiguous. We also want to learn which answers don't help, without collecting personal data. The API must stay stateless (any instance can serve any request).

## Decision

### Memory

- The last 3 turns of each chat session (the browser's random `session_id`) are stored **in the cache layer** with a 30-minute idle expiry: in memory by default, Redis when scaled out. They are never kept in the API process.
- A message counts as a **follow-up** when it is short and refers back ("it", "that", "there"…) or continues the previous one ("and…", "what about…"). The rule is small and explainable on purpose.
- For a follow-up, retrieval runs twice: on the message alone, and on the previous question plus the message. **The context wins only if it makes the best match at least 0.1 more confident.** Plain concatenation sometimes let the previous question take over ("how do I delete it?" after "how do I create an account?" found *creating*).
- RAG answers also receive the recent turns, in a sanitized `<history>` block. The system prompt says history only resolves references; facts still come from the FAQs.
- The answer cache keys on the contextualized question, and for RAG also on the history, so a follow-up never receives an answer cached for a different conversation.

Measured with `make eval` on 12 follow-ups and 6 topic switches, written by hand:

| | Without memory | With memory |
|---|---|---|
| Follow-ups | 33.3% | **83.3%** |
| Topic switches (must ignore the context) | 100% | **100%** |

The 0.1 margin was chosen on these same 18 cases (plain concatenation scored 75% and 83%), so treat the numbers as indicative.

### Feedback

- Every delivered reply gets a fresh `message_id`, even when it comes from the cache. The server briefly remembers what that reply was (top FAQ, mode, confidence, whether it was a fallback) for 24 hours.
- `POST /feedback {message_id, helpful}` stores a vote in SQLite (`FeedbackRepository`). Voting again changes the vote. Only ids this server issued can be rated, so random ids can't pollute the data.
- **No user text is stored**, only which FAQ was answered and how. Admins see the helpful rate and the FAQs most often rated unhelpful (`GET /feedback/summary`, admin only).

## Consequences

- Follow-ups work for extractive and RAG answers alike, with no LLM required.
- Session data and reply ids use their own cache instance, so heavy answer caching can't evict them.
- Without question text, the analytics show *which answers* fail but not *what people asked*. Storing anonymized questions would need an explicit privacy decision.
- The follow-up rule is English-only and heuristic. An LLM query rewriter could do better when RAG is enabled.
