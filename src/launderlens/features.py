"""One row of numbers per account for the model."""
from __future__ import annotations

import math

import numpy as np

from .data import Graph
from .patterns import DETECTORS, REPORT_LIMIT

NAMES = ["payments out", "payments in", "money out", "money in", "money kept", "receivers", "senders", "average payment",
         "largest payment", "payment variety", "share just under the limit", "share of round amounts", "median hours held",
         "busiest day share", "night share", "active days", "share returned to senders", "risk of neighbours",
         "pattern: structuring", "pattern: fan", "pattern: pass-through", "pattern: round trip"]


def build(g: Graph) -> tuple[list[str], np.ndarray, list[list]]:
    accounts, rows, patterns = g.accounts, [], []
    for a in accounts:
        out, into = g.out.get(a, []), g.into.get(a, [])
        every = sorted(out + into, key=lambda t: t.hour)
        sent, got = sum(t.amount for t in out), sum(t.amount for t in into)
        amounts = np.array([t.amount for t in every])
        held, i = [], 0
        for t in into:  # how long until the next payment leaves
            while i < len(out) and out[i].hour < t.hour:
                i += 1
            if i < len(out):
                held.append(out[i].hour - t.hour)
        days = [int(t.hour // 24) for t in every]
        senders = {t.source for t in into}
        hits = [fn(g, a) for fn in DETECTORS.values()]
        patterns.append([p for p in hits if p])
        rows.append([
            math.log1p(len(out)), math.log1p(len(into)), math.log1p(sent), math.log1p(got),
            abs(got - sent) / max(got, sent), len({t.target for t in out}), len(senders),
            math.log1p(amounts.mean()), math.log1p(amounts.max()), amounts.std() / amounts.mean(),
            np.mean((amounts >= 0.8 * REPORT_LIMIT) & (amounts < REPORT_LIMIT)), np.mean(amounts % 100 == 0),
            float(np.median(held)) if held else 999.0, max(days.count(d) for d in set(days)) / len(days),
            np.mean([t.hour % 24 < 6 for t in every]), len(set(days)),
            sum(t.amount for t in out if t.target in senders) / sent if sent else 0.0, 0.0,
            *(p.total if p else 0.0 for p in hits)])
    x = np.array(rows, dtype=float)
    x[:, -4:] = np.log1p(x[:, -4:])
    # Laundering is a team effort, so an account looks worse next to others with patterns.
    index = {a: i for i, a in enumerate(accounts)}
    flagged = np.array([bool(p) for p in patterns], dtype=float)
    for a, i in index.items():
        near = {index[t.target] for t in g.out.get(a, [])} | {index[t.source] for t in g.into.get(a, [])}
        x[i, NAMES.index("risk of neighbours")] = np.mean([flagged[j] for j in near]) if near else 0.0
    return accounts, x, patterns
