"""Detectors for known laundering shapes. Each hit lists the exact transfers behind it."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass

from .data import Graph, Transfer

REPORT_LIMIT = 10_000.0


@dataclass(frozen=True)
class Pattern:
    kind: str
    account: str
    transfers: tuple[Transfer, ...]
    why: str

    @property
    def total(self) -> float:
        return sum(t.amount for t in self.transfers)


def _window(items: list[Transfer], start: float, hours: float) -> list[Transfer]:
    lo = bisect_left(items, start, key=lambda t: t.hour)
    return items[lo:bisect_right(items, start + hours, key=lambda t: t.hour)]


def _best_window(items: list[Transfer], hours: float, key) -> list[Transfer]:
    return max((_window(items, t.hour, hours) for t in items), key=key, default=[])


def structuring(g: Graph, account: str) -> Pattern | None:
    """Several payments kept just below the reporting limit."""
    for items in (g.out.get(account, []), g.into.get(account, [])):
        near = [t for t in items if 0.8 * REPORT_LIMIT <= t.amount < REPORT_LIMIT]
        best = _best_window(near, 96, len)
        if len(best) >= 3:
            return Pattern("structuring", account, tuple(best),
                           f"{len(best)} payments just under {REPORT_LIMIT:,.0f} within 4 days")
    return None


def fan(g: Graph, account: str) -> Pattern | None:
    """Many accounts pay in and the money leaves again, or the reverse."""
    people = lambda items, side: len({getattr(t, side) for t in items})
    collected = _best_window(g.into.get(account, []), 72, lambda w: people(w, "source"))
    if people(collected, "source") >= 6:
        end = collected[-1].hour
        gone = [t for t in _window(g.out.get(account, []), collected[0].hour, end - collected[0].hour + 72)]
        came, left = sum(t.amount for t in collected), sum(t.amount for t in gone)
        if 0.6 * came <= left <= 1.1 * came and people(gone, "target") <= 3:
            return Pattern("collection", account, tuple(collected + gone),
                           f"{people(collected, 'source')} senders paid in {came:,.0f} and {left / came:.0%} left within 3 days")
    spread = _best_window(g.out.get(account, []), 72, lambda w: people(w, "target"))
    if people(spread, "target") >= 6:
        came_in = _window(g.into.get(account, []), spread[0].hour - 72, spread[-1].hour - spread[0].hour + 72)
        came, left = sum(t.amount for t in came_in), sum(t.amount for t in spread)
        if came and 0.6 * came <= left <= 1.1 * came and people(came_in, "source") <= 3:
            return Pattern("distribution", account, tuple(came_in + spread),
                           f"{came:,.0f} arrived and was split among {people(spread, 'target')} accounts within 3 days")
    return None


def pass_through(g: Graph, account: str) -> Pattern | None:
    """Money that leaves within a day of arriving, almost in full, more than once."""
    pairs: list[Transfer] = []
    used: set[str] = set()
    for t in g.into.get(account, []):
        if t.amount < 1000:
            continue
        for o in _window(g.out.get(account, []), t.hour, 24):
            if o.id not in used and 0.85 * t.amount <= o.amount <= t.amount and o.target != t.source:
                used.add(o.id)
                pairs += [t, o]
                break
    if len(pairs) >= 4:
        return Pattern("pass-through", account, tuple(pairs), f"{len(pairs) // 2} payments left within a day, at least 85% intact")
    return None


def cycle(g: Graph, account: str, max_hops: int = 5, budget: int = 4000) -> Pattern | None:
    """Money that returns to where it started, through accounts that keep a small cut."""
    for first in g.out.get(account, []):
        if first.amount < 1000:
            continue
        stack = [(first, (first,))]
        while stack and budget > 0:
            last, path = stack.pop()
            for t in _window(g.out.get(last.target, []), last.hour, 72):
                budget -= 1
                if not 0.8 * last.amount <= t.amount <= 1.02 * last.amount or any(t.target == p.source for p in path[1:]):
                    continue
                if t.target == account:
                    if len(path) >= 2:
                        full = path + (t,)
                        return Pattern("round trip", account, full, f"{first.amount:,.0f} came back after {len(full)} hops")
                elif len(path) + 1 < max_hops and t.target != last.target:
                    stack.append((t, path + (t,)))
    return None


DETECTORS = {"structuring": structuring, "fan": fan, "pass_through": pass_through, "cycle": cycle}


def find_patterns(g: Graph, account: str) -> list[Pattern]:
    return [p for fn in DETECTORS.values() if (p := fn(g, account))]
