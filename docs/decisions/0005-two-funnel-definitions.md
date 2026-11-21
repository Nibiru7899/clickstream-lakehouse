# 0005 — Two funnel definitions: any-order and strict

**Context.** In this dataset a purchase often has no cart event in the same session. A strictly
ordered funnel alone would understate conversion.

**Decision.** `fct_session_funnel` reports both. Any-order counts sessions with each step in any
order. Strict follows one (user, product) pair: view, then cart within 24 h, then purchase within
24 h of that cart. Both share one output shape so the dashboard can toggle between them.

**Evidence (Oct + Nov 2019; measured 2026-11-21).**
- Purchasing sessions with no cart event: 33.06% over both months (464,801 of 1,406,017). By
  month: Oct 53.70% (338,729 of 630,790), Nov about 16.3% (126,072 of 775,227, derived by
  subtraction). The share changes sharply between months.
- Any-order: 23,489,759 sessions with a view; cart rate 9.86%; purchase rate 40.40%.
- Strict: 56,207,099 user-product pairs with a view; cart rate 3.68%; purchase rate 40.85%.
- By month (any-order cart rate / purchase rate): Oct 6.08% / 50.73%, Nov 12.40% / 37.01%.

**Consequences.** Every funnel number states which definition it uses. The two rates are not
comparable to each other by design: the units differ (sessions against shopper-product pairs). A
strict pair is dated by its first view, so a pair first viewed in October can be completed in
November; per-month strict figures therefore leak slightly across the month boundary. The
month-to-month swings are measured, not explained here; they may reflect tracking changes or
seasonality (November includes Black Friday) and have not been investigated.
