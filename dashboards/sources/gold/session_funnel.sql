select
    event_date,
    funnel_mode,
    unit,
    view_units,
    view_cart_units,
    cart_units,
    cart_purchase_units,
    cart_rate,
    purchase_rate
from fct_session_funnel
order by event_date, funnel_mode
