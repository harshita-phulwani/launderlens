"""A synthetic bank with planted laundering rings and honest look-alikes."""
from __future__ import annotations

import random

from .data import Transfer

HOURS = 24 * 60
KINDS = ("structuring", "collection", "distribution", "round trip", "layered chain")


def generate(seed: int, people: int = 1500, rings: int = 14, subtle: float = 0.35) -> tuple[list[Transfer], dict[str, str]]:
    """Returns transfers and {account: ring kind}. ``subtle`` rings avoid the obvious thresholds."""
    rng = random.Random(seed)
    rows: list[tuple[float, str, str, float]] = []
    dirty: dict[str, str] = {}
    person = [f"P{i:05d}" for i in range(people)]
    shops = [f"SHOP{i:03d}" for i in range(people // 25)]
    firms = [f"FIRM{i:03d}" for i in range(people // 50)]
    day = lambda: rng.uniform(7, 23)

    def pay(hour: float, a: str, b: str, amount: float) -> None:
        if a != b and 0 <= hour < HOURS:
            rows.append((hour, a, b, round(max(1.0, amount), 2)))

    friends = {p: rng.sample(person, 4) for p in person}
    for p in person:
        firm, salary = rng.choice(firms), rng.lognormvariate(8.0, 0.4)
        for month in range(2):
            pay(month * 720 + 24 + rng.uniform(8, 12), firm, p, salary)
        for _ in range(rng.randint(3, 14)):
            pay(rng.randrange(60) * 24 + day(), p, rng.choice(shops), rng.lognormvariate(3.4, 0.9))
        for _ in range(rng.randint(0, 4)):
            pay(rng.randrange(60) * 24 + day(), p, rng.choice(friends[p]), rng.choice([20, 50, 100, rng.lognormvariate(4, 1)]))
        if rng.random() < 0.03:  # a car, or a deposit for a flat
            pay(rng.randrange(60) * 24 + day(), p, rng.choice(person), rng.uniform(5000, 30000))
    for shop in shops:
        for week in range(8):
            pay(week * 168 + rng.uniform(8, 18), shop, rng.choice(firms), rng.uniform(2000, 14000))

    # Honest behaviour that looks suspicious. Without it every detector looks brilliant.
    for _ in range(people // 100):
        organiser, start = rng.choice(person), rng.uniform(0, HOURS - 200)
        share = rng.uniform(80, 400)
        group = rng.sample(person, rng.randint(6, 12))  # a group trip: many pay in, one payment out
        for q in group:
            pay(start + rng.uniform(0, 60), q, organiser, share)
        pay(start + rng.uniform(61, 90), organiser, rng.choice(shops), share * len(group) * rng.uniform(0.9, 1.0))
    for _ in range(people // 150):
        builder, start = rng.choice(person), rng.uniform(0, HOURS - 200)
        for _ in range(rng.randint(3, 5)):  # a builder paid in stages, each near 9,000
            pay(start + rng.uniform(0, 90), rng.choice(firms), builder, rng.uniform(8000, 9900))
    for _ in range(people // 150):
        landlord = rng.choice(person)  # rent comes in, the mortgage goes out
        for month in range(2):
            rent = rng.uniform(1200, 2500)
            for k in range(2):
                pay(month * 720 + 30 + k, rng.choice(friends[landlord]), landlord, rent)
                pay(month * 720 + 40 + k, landlord, rng.choice(firms), rent * rng.uniform(0.86, 0.99))

    for ring in range(rings):
        kind, sly = KINDS[ring % len(KINDS)], rng.random() < subtle
        size = rng.randint(7, 12)
        crew = rng.sample([p for p in person if p not in dirty], size)
        start, slow = rng.uniform(0, HOURS - 500), 3.0 if sly else 1.0
        cash = rng.uniform(30_000, 120_000) * (0.4 if sly else 1.0)
        boss = crew[0]
        if kind == "structuring":
            for mule in crew[1:]:
                for _ in range(rng.randint(3, 5)):
                    pay(start + rng.uniform(0, 80 * slow), mule, boss, rng.uniform(5500, 7900) if sly else rng.uniform(8200, 9950))
        elif kind in ("collection", "distribution"):
            part = cash / (size - 2)
            for i, mule in enumerate(crew[2:]):
                a, b = (mule, boss) if kind == "collection" else (boss, mule)
                pay(start + 24 + rng.uniform(0, 50 * slow), a, b, part * rng.uniform(0.7, 1.3))
            first, last = (start + 24 + 55 * slow, start) if kind == "collection" else (0, start)
            pay(first if kind == "collection" else last, *((boss, crew[1]) if kind == "collection" else (crew[1], boss)), cash * rng.uniform(0.9, 0.98))
        elif kind == "round trip":
            for lap in range(2):
                amount, hour = cash / 2, start + lap * 150
                loop = crew[:rng.randint(3, 5)]
                for a, b in zip(loop, loop[1:] + loop[:1]):
                    pay(hour, a, b, amount)
                    hour += rng.uniform(3, 20 * slow)
                    amount *= rng.uniform(0.92, 0.99)
            crew = loop
        else:
            for lap in range(3):
                amount, hour = cash / 3, start + lap * 100
                for a, b in zip(crew, crew[1:]):
                    pay(hour, a, b, amount)
                    hour += rng.uniform(1, 14 * slow)
                    amount *= rng.uniform(0.9, 0.99)
        dirty.update({p: kind for p in crew})
    rows.sort()
    transfers = [Transfer(f"T{i:06d}", *r) for i, r in enumerate(rows)]
    seen = {t.source for t in transfers} | {t.target for t in transfers}
    return transfers, {a: k for a, k in dirty.items() if a in seen}
