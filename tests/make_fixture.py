"""Generate the committed 10k-row fixture (deterministic). Run: uv run python tests/make_fixture.py"""

import csv
import gzip
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).parent / "fixtures" / "events_sample.csv.gz"
HEADER = [
    "event_time", "event_type", "product_id", "category_id",
    "category_code", "brand", "price", "user_id", "user_session",
]  # fmt: skip
CATS = [
    ("electronics.smartphone", 2053013555631882655),
    ("appliances.kitchen.washer", 2053013563810775923),
    ("computers.notebook", 2053013552326770905),
    (None, 2053013553559896355),
]
BRANDS = ["samsung", "apple", "xiaomi", "lg", None]


def build() -> list[list[str]]:
    rnd = random.Random(42)
    start = datetime(2019, 10, 1)
    rows: list[list[str]] = []
    n_users = 400
    while len(rows) < 9_980:
        user = 500_000_000 + rnd.randrange(n_users)
        session = str(uuid.UUID(int=rnd.getrandbits(128), version=4))
        t = start + timedelta(days=rnd.randrange(21), seconds=rnd.randrange(86_400))
        product = 1_000_000 + rnd.randrange(300)
        cat_code, cat_id = CATS[product % len(CATS)]
        brand = BRANDS[product % len(BRANDS)]
        price = round(10 + (product % 97) * 7.3, 2)
        steps = ["view"] * rnd.randint(1, 4)
        if rnd.random() < 0.3:
            steps.append("cart")
            if rnd.random() < 0.4:
                steps.append("purchase")
        for et in steps:
            t += timedelta(seconds=rnd.randrange(5, 600))
            rows.append([
                f"{t:%Y-%m-%d %H:%M:%S} UTC", et, str(product), str(cat_id),
                cat_code or "", brand or "", f"{price:.2f}", str(user),
                "" if rnd.random() < 0.01 else session,
            ])  # fmt: skip
    rows = rows[:9_980]
    rows.append(list(rows[10]))  # exact duplicate (kept in Bronze, removed in staging)
    rows.append(list(rows[11]))
    bad_price = list(rows[20])
    bad_price[6] = "0.00"
    rows.append(bad_price)
    neg_price = list(rows[21])
    neg_price[6] = "-5.00"
    rows.append(neg_price)
    bad_type = list(rows[30])
    bad_type[1] = "remove_from_cart"
    rows.append(bad_type)
    bad_time = list(rows[40])
    bad_time[0] = "not a time"
    rows.append(bad_time)
    no_user = list(rows[50])
    no_user[7] = ""
    rows.append(no_user)
    return rows


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = build()
    with gzip.open(OUT, "wt", newline="", encoding="utf-8", compresslevel=9) as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)
    print(f"{OUT} rows={len(rows)}")


if __name__ == "__main__":
    main()
