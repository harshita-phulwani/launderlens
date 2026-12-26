"""Rank accounts. Trained on synthetic banks, then applied to one it has not seen."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import ExtraTreesClassifier

from .data import Graph, Transfer
from .features import NAMES, build
from .patterns import Pattern
from .synth import generate


@dataclass
class Alert:
    account: str
    score: float
    patterns: list[Pattern]
    signals: list[str]


class Ranker:
    def __init__(self, trees: int = 300, seed: int = 0) -> None:
        self.model = ExtraTreesClassifier(trees, min_samples_leaf=3, class_weight="balanced_subsample",
                                          max_features=0.4, random_state=seed, n_jobs=4)

    def fit(self, banks: list[tuple[list[Transfer], set[str]]]) -> "Ranker":
        xs, ys = [], []
        for transfers, dirty in banks:
            accounts, x, _ = build(Graph(transfers))
            xs.append(x)
            ys.append(np.array([a in dirty for a in accounts]))
        x, y = np.vstack(xs), np.concatenate(ys)
        self.model.fit(x, y)
        clean = x[~y]
        self.middle = np.median(clean, axis=0)
        self.spread = np.percentile(clean, 95, axis=0) - np.percentile(clean, 5, axis=0)
        return self

    def score(self, x: np.ndarray) -> np.ndarray:
        return self.model.predict_proba(x)[:, 1]

    def rank(self, transfers: list[Transfer], limit: int = 50) -> list[Alert]:
        accounts, x, patterns = build(Graph(transfers))
        scores = self.score(x)
        order = sorted(range(len(accounts)), key=lambda i: (-scores[i], accounts[i]))[:limit]
        return [Alert(accounts[i], float(scores[i]), patterns[i], self._signals(x[i])) for i in order]

    def _signals(self, row: np.ndarray) -> list[str]:
        """The features furthest from normal, weighted by how much the model uses them."""
        away = np.abs(row - self.middle) / np.maximum(self.spread, 1e-6)
        away = np.minimum(away, 5) * self.model.feature_importances_
        return [NAMES[i] for i in np.argsort(-away)[:3] if away[i] > 0 and not NAMES[i].startswith("pattern")]


def default_ranker(banks: int = 6, people: int = 1000) -> Ranker:
    return Ranker().fit([(t, set(d)) for t, d in (generate(1000 + i, people) for i in range(banks))])
