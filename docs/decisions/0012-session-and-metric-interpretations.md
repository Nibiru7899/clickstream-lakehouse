# 0012 — How the frozen metric definitions were made executable

CONTEXT §6 fixes the definitions. Where the text left room, these are the exact choices
implemented in `dbt/models`. None changes a definition; each makes one precise.

- **Session break on `user_session` change** only fires when the previous and current values are
  both non-NULL and differ. A NULL (about 1% in the fixture, real rate to be measured) never
  splits a session on its own.
- **Session id** is `hash(user_id, session_start)`, which depends only on earlier events, so the
  incremental model can recompute the last 2 days and match a full rebuild.
- **Any-order funnel** unit is a session. `cart_rate = view_cart_units / view_units`,
  `purchase_rate = cart_purchase_units / cart_units`.
- **Strict funnel** unit is a (user, product) pair across sessions, dated by the pair's first
  view. A cart counts if a view of that product precedes it by at most 24 h; a purchase counts if
  a counted cart precedes it by at most 24 h.
- **Cart abandonment** unit is the first cart of a (user, product) per UTC day; abandoned means no
  purchase of that product by that user within 24 h after the cart.
- **Retention** cohort is the Monday of the first active ISO week. Excluded: the first data week
  (burn-in, `burn_in_weeks`) and any (cohort, k) whose week is not fully inside the data range.
- **Flags only, never drops:** `is_bot_user` = more than 1,000 events by one user on one UTC day;
  `is_price_outlier` = price above 2,000. Both thresholds are dbt vars and will be checked against
  the real distribution before any number is quoted.
