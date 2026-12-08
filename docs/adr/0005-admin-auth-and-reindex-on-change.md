# 5. Admin authentication and re-indexing on change

- **Status:** Accepted
- **Date:** 2026-12-07

## Context

Admins edit FAQs at `/admin`. Two questions follow: how to protect the write endpoints, and how to make sure the assistant answers from the edited content right away.

## Decision

### Storage

FAQs move from the JSON file to **SQLite** (SQLModel), behind a `FaqRepository` interface. The JSON file only seeds an empty database on first start. A unique, case-insensitive question key prevents duplicate questions at the database level.

### Authentication

- **One admin account, configured through the environment:** a username, an **argon2id** hash of the password and a JWT secret of at least 32 characters. `make admin-credentials` generates them. There is no user table, and no password stored in code or in the database.
- Sign-in returns a **short-lived JWT (30 min)** in a cookie that is **httpOnly** (JavaScript can't read it, so cross-site scripting can't steal it), **Secure** (sent over HTTPS only) and **SameSite=Strict** (not sent on cross-site requests, which blocks CSRF on the write endpoints).
- Tokens are verified with a pinned algorithm (HS256) plus issuer, audience, expiry and role checks, so "alg: none" and tampered tokens are rejected.
- The password check always runs, even for an unknown username, so response time does not reveal which usernames exist. Sign-in is rate-limited separately: **5 attempts per minute per IP**.
- Admin settings are all-or-nothing and **required in production** (the app refuses to start without them). In development they are optional: the chat works and the admin endpoints answer "not set up".

### Re-indexing (Observer)

`FaqAdminService` publishes `FaqsChanged` on an `EventBus` after every create, update or delete. `IndexUpdater` subscribes and rebuilds the search index in a worker thread, one rebuild at a time in FIFO order, so the last edit is always indexed last. The API call returns after the rebuild (about 0.3 s for 64 FAQs), so the next chat message already uses the change. Chat requests keep using the previous index until the new one is swapped in.

Cached answers never go stale: cache keys include a fingerprint of the indexed content, which changes on every edit.

## Consequences

- Adding another reaction to FAQ changes (an audit log, a webhook) means adding one subscriber, with no change to `FaqAdminService`.
- **Multiple API instances:** an edit rebuilds the index only on the instance that handled it. Other instances keep their index until they restart. The answer cache stays correct (its keys carry the fingerprint), but to scale out, the next step is to publish `FaqsChanged` through Redis pub/sub so every instance rebuilds.
- SQLite fits a single instance. For several instances, use a server database (PostgreSQL): only the engine URL and the repository change.
