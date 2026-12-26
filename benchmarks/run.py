"""If a team can review N accounts, how many of them are really laundering?

Trained on some synthetic banks and tested on others. The baseline is the
classic rule set: large payments and payments just under the limit.
Run: python benchmarks/run.py [--quick]
"""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from launderlens.data import Graph
from launderlens.features import build
from launderlens.model import Ranker
from launderlens.patterns import REPORT_LIMIT
from launderlens.synth import generate

BUDGETS = (25, 50, 100)


def bank(job):
    seed, subtle = job
    transfers, dirty = generate(seed, 1500, subtle=subtle)
    graph = Graph(transfers)
    accounts, x, patterns = build(graph)
    rules = np.array([sum((t.amount >= REPORT_LIMIT) + 2 * (0.8 * REPORT_LIMIT <= t.amount < REPORT_LIMIT)
                          for t in graph.out.get(a, []) + graph.into.get(a, [])) for a in accounts], dtype=float)
    named = np.array([sum(p.total for p in ps) for ps in patterns])
    return x, np.array([a in dirty for a in accounts]), rules, named, [dirty.get(a) for a in accounts]


def precision(scores, y, k):
    return float(y[np.argsort(-scores, kind="stable")[:k]].mean())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="fewer banks, and do not save results")
    quick = parser.parse_args().quick
    train, test = (4, 2) if quick else (12, 10)
    jobs = [(100 + i, 0.35) for i in range(train)] + [(9000 + i, 0.35) for i in range(test)] + [(9500 + i, 1.0) for i in range(test)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        banks = list(pool.map(bank, jobs))
    ranker = Ranker()
    ranker.model.fit(np.vstack([b[0] for b in banks[:train]]), np.concatenate([b[1] for b in banks[:train]]))

    def evaluate(group):
        scored = [(ranker.score(b[0]), *b[1:]) for b in group]
        table = {name: {str(k): round(float(np.mean([precision(s[i], s[1], k) for s in scored])), 4) for k in BUDGETS}
                 for name, i in (("launderlens", 0), ("patterns only", 3), ("threshold rules", 2))}
        found, total = {}, {}
        for scores, y, _, _, kinds in scored:
            top = set(np.argsort(-scores, kind="stable")[:100])
            for i, kind in enumerate(kinds):
                if kind:
                    total[kind] = total.get(kind, 0) + 1
                    found[kind] = found.get(kind, 0) + (i in top)
        return {"precision_at": table, "found_in_top_100": {k: round(found[k] / total[k], 4) for k in sorted(total)}}

    results = {"train_banks": train, "test_banks": test,
               "accounts_per_bank": round(float(np.mean([len(b[1]) for b in banks]))),
               "laundering_share": round(float(np.mean([b[1].mean() for b in banks])), 4),
               "normal_mix": evaluate(banks[train:train + test]), "all_rings_subtle": evaluate(banks[train + test:])}
    print(json.dumps(results, indent=2))
    if not quick:
        (Path(__file__).parent / "results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    p = results["normal_mix"]["precision_at"]
    assert p["launderlens"]["50"] > p["threshold rules"]["50"]
