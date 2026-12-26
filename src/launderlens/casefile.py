"""A self-contained HTML case file. Every claim lists the transfers behind it."""
from __future__ import annotations

import math
from html import escape

from .data import Transfer
from .model import Alert

_CSS = """
:root{color-scheme:light dark;--bg:light-dark(#fff,#06222e);--ink:light-dark(#06222e,#e6f5fa);--band:light-dark(#dff1f7,#0d3546);--line:light-dark(#b9d6e0,#2a5568);--hot:#ff2e7e}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,sans-serif}
header{background:var(--band);padding:32px max(5vw,16px)}h1{margin:0 0 8px;font-size:36px;line-height:1.1}main{padding:24px max(5vw,16px);max-width:1200px}
svg{width:100%;height:auto;max-height:520px}text{fill:var(--ink);font-size:15px;stroke:var(--bg);stroke-width:5px;paint-order:stroke}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}
th,td{text-align:left;padding:8px 12px 8px 0;border-bottom:1px solid var(--line)}td:last-child,th:last-child{text-align:right;font-variant-numeric:tabular-nums}
"""


def _picture(account: str, transfers: list[Transfer], limit: int = 16) -> str:
    totals: dict[tuple[str, str], float] = {}
    for t in transfers:
        totals[(t.source, t.target)] = totals.get((t.source, t.target), 0) + t.amount
    weight: dict[str, float] = {}
    for pair, amount in totals.items():
        for a in pair:
            weight[a] = weight.get(a, 0) + amount
    others = sorted((a for a in weight if a != account), key=lambda a: -weight[a])
    shown, hidden = others[:limit], len(others) - limit
    spot = {account: (400.0, 240.0)}
    for i, a in enumerate(shown):
        angle = 2 * math.pi * i / max(1, len(shown)) - math.pi / 2
        spot[a] = (400 + 290 * math.cos(angle), 240 + 180 * math.sin(angle))
    top = max(totals.values(), default=1)
    out = ['<svg viewBox="0 0 800 480" role="img" aria-label="Money flow around the account"><defs><marker id="a" viewBox="0 0 8 8" '
           'refX="7" refY="4" markerWidth="7" markerHeight="7" markerUnits="userSpaceOnUse" orient="auto"><path d="M0 0L8 4L0 8z" fill="var(--ink)"/></marker></defs>']
    for (a, b), amount in totals.items():
        if a in spot and b in spot:
            (x1, y1), (x2, y2) = spot[a], spot[b]
            d = math.hypot(x2 - x1, y2 - y1) or 1
            r = 26 if b == account else 12
            out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2 - (x2 - x1) / d * r:.0f}" y2="{y2 - (y2 - y1) / d * r:.0f}" stroke="var(--ink)" '
                       f'stroke-opacity=".55" stroke-width="{1 + 5 * amount / top:.1f}" marker-end="url(#a)"/>')
    for a, (x, y) in spot.items():
        main = a == account
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{22 if main else 9}" fill="{"var(--hot)" if main else "var(--line)"}"/>'
                   f'<text x="{x:.0f}" y="{y + (42 if main else 28):.0f}" text-anchor="middle">{escape(a)}</text>')
    if hidden > 0:
        out.append(f'<text x="790" y="470" text-anchor="end">{hidden} smaller accounts not drawn</text>')
    return "".join(out) + "</svg>"


def case_html(alert: Alert, transfers: list[Transfer]) -> str:
    cited = {t.id: t for p in alert.patterns for t in p.transfers}
    around = list(cited.values()) or [t for t in transfers if alert.account in (t.source, t.target)]
    around.sort(key=lambda t: t.hour)
    found = "".join(f"<li><strong>{escape(p.kind.capitalize())}</strong>: {escape(p.why)}. Transfers: {escape(', '.join(t.id for t in p.transfers))}.</li>"
                    for p in alert.patterns) or "<li>No named pattern. The model ranked this account on its overall behaviour.</li>"
    rows = "".join(f"<tr><td>{escape(t.id)}</td><td>day {int(t.hour // 24) + 1}, {int(t.hour % 24):02d}:{int(t.hour % 1 * 60):02d}</td>"
                   f"<td>{escape(t.source)}</td><td>{escape(t.target)}</td><td>{t.amount:,.2f}</td></tr>" for t in around)
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Case {escape(alert.account)}</title>'
            f"<style>{_CSS}</style><header><h1>Case {escape(alert.account)}</h1>Ranking score {alert.score:.2f}. This is a lead for an investigator, not a finding of guilt.</header>"
            f"<main>{_picture(alert.account, around)}<h2>What was found</h2><ul>{found}</ul>"
            f"<p>Unusual for this account: {escape(', '.join(alert.signals) or 'nothing beyond the patterns above')}.</p>"
            f'<h2>Transfers</h2><div class="scroll"><table><tr><th>ID</th><th>Time</th><th>From</th><th>To</th><th>Amount</th></tr>{rows}</table></div></main></html>')
