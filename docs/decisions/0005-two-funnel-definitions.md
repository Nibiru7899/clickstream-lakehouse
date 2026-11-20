# 0005 — Two funnel definitions: any-order and strict

**Context.** In this dataset a purchase often has no cart event in the same session (rate to be
measured). A strictly ordered funnel alone would understate conversion.

**Decision.** `fct_session_funnel` reports both. Any-order counts sessions with each step in any
order. Strict follows one (user, product) pair: view, then cart within 24 h, then purchase within
24 h of that cart. Both share one output shape so the dashboard can toggle between them.

**Consequences.** Every funnel number states which definition it uses. The two rates are not
comparable to each other by design; the dashboard explains the difference in plain language.

**Evidence.** Pending: both funnel rates and the share of purchases with no cart (CONTEXT E4).
