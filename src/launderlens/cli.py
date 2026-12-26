from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from .casefile import case_html
from .data import load_csv, save_csv
from .model import default_ranker
from .synth import generate


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="launderlens", description="Rank accounts by laundering risk and explain why.")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("generate", help="write a synthetic bank to CSV")
    p.add_argument("out")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--people", type=int, default=1500)
    p = sub.add_parser("investigate", help="rank accounts and write case files")
    p.add_argument("csv", help="columns: id, hour, source, target, amount")
    p.add_argument("--budget", type=int, default=20, help="how many alerts your team can review")
    p.add_argument("--out", default="out/cases")
    args = parser.parse_args(argv)
    try:
        if args.command == "generate":
            transfers, dirty = generate(args.seed, args.people)
            save_csv(transfers, args.out)
            print(f"Wrote {len(transfers)} transfers to {args.out}. {len(dirty)} accounts belong to planted rings.")
            return 0
        transfers = load_csv(args.csv)
        if not transfers:
            raise ValueError("the file has no transfers")
        print("Training on synthetic banks...")
        alerts = default_ranker().rank(transfers, args.budget)
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        for i, alert in enumerate(alerts, 1):
            name = f"{i:03d}-{re.sub(r'[^A-Za-z0-9_-]', '_', alert.account)[:60]}.html"
            (folder / name).write_text(case_html(alert, transfers), encoding="utf-8")
            print(f"{i:3}  {alert.score:.2f}  {alert.account:12} {'; '.join(p.why for p in alert.patterns) or ', '.join(alert.signals)}")
        print(f"Case files are in {folder}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"launderlens: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
