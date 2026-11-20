select
    cat_l1,
    cat_l2,
    sum(carted_pairs) as carted_pairs,
    sum(abandoned_pairs) as abandoned_pairs,
    cast(sum(abandoned_pairs) as double) / sum(carted_pairs) as abandonment_rate,
    cast(sum(abandoned_value) as double) as abandoned_value
from fct_cart_abandonment
group by cat_l1, cat_l2
