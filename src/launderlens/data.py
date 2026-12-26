from __future__ import annotations

import csv
import math
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Transfer:
    id: str
    hour: float      # hours since the start of the data
    source: str
    target: str
    amount: float


@dataclass
class Graph:
    """Transfers indexed by account, sorted by time."""
    transfers: list[Transfer]
    out: dict[str, list[Transfer]] = field(default_factory=lambda: defaultdict(list))
    into: dict[str, list[Transfer]] = field(default_factory=lambda: defaultdict(list))

    def __post_init__(self) -> None:
        self.transfers = sorted(self.transfers, key=lambda t: (t.hour, t.id))
        for t in self.transfers:
            self.out[t.source].append(t)
            self.into[t.target].append(t)

    @property
    def accounts(self) -> list[str]:
        return sorted(set(self.out) | set(self.into))


COLUMNS = ["id", "hour", "source", "target", "amount"]


def load_csv(path: str | Path) -> list[Transfer]:
    rows, seen = [], set()
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if missing := set(COLUMNS) - set(reader.fieldnames or []):
            raise ValueError(f"{path}: missing columns {', '.join(sorted(missing))}")
        for number, row in enumerate(reader, 2):
            try:
                t = Transfer(row["id"], float(row["hour"]), row["source"], row["target"], float(row["amount"]))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"{path}:{number}: {exc}") from exc
            if not (math.isfinite(t.amount) and math.isfinite(t.hour)) or t.amount <= 0:
                raise ValueError(f"{path}:{number}: amount must be positive and finite")
            if t.id in seen:
                raise ValueError(f"{path}:{number}: duplicate id {t.id!r}")
            seen.add(t.id)
            rows.append(t)
    return rows


def save_csv(transfers: list[Transfer], path: str | Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(COLUMNS)
        writer.writerows((t.id, round(t.hour, 3), t.source, t.target, f"{t.amount:.2f}") for t in transfers)
