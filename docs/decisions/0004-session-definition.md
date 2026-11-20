# 0004 — Rebuilt 30-minute sessions instead of trusting `user_session`

**Context.** The meaning of the provided `user_session` is undocumented.

**Decision.** `int_sessions_rebuilt` starts a new session when the gap to the user's previous event
exceeds 30 minutes, or the provided `user_session` changes between two non-NULL values (details in
ADR 0012). The id is `hash(user_id, session_start)`.

**Consequences.** One defensible, comparable definition. The agreement between rebuilt sessions
and the provided id is a measurement, not an assumption.

**Evidence.** Pending: session agreement % (CONTEXT E3) is recorded in `docs/PROGRESS.md` after the
full-data run. No figure is quoted here until then.
