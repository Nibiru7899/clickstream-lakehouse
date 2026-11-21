# 0004 — Rebuilt 30-minute sessions instead of trusting `user_session`

**Context.** The meaning of the provided `user_session` is undocumented. CONTEXT E3 hypothesised
that gap-based sessions would agree with the provided ids for more than 95% of events.

**Decision.** `int_sessions_rebuilt` starts a new session when the gap to the user's previous event
exceeds 30 minutes, or the provided `user_session` changes between two non-NULL values (details in
ADR 0012). The id is `hash(user_id, session_start)`.

**Evidence (Oct + Nov 2019, 109,563,347 events; measured 2026-11-21).** Compared with sessions
built from the 30-minute rule alone (18,746,061 sessions) and the 22,995,676 provided ids:
- 98.23% of provided ids lie inside exactly one gap-based session. A provided id is rarely cut by
  a 30-minute silence.
- Only 84.46% of gap-based sessions contain at most one provided id, covering 67.60% of events.
  In the rest, the provided id changes without a 30-minute gap (for example several tabs or
  devices), so the provided ids are finer than gap sessions.
- The E3 hypothesis (more than 95% of events) is **not met**: 67.6%.

**Consequences.** Gap-only sessions would merge different provided sessions for about a third of
events, and provided ids alone would ignore real inactivity gaps. The combined rule keeps both
boundaries, so rebuilt sessions are never coarser than the provided ids. Funnel counts per session
depend on this choice and are reported with their definition (ADR 0005).
