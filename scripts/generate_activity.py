"""Generate profile SVGs from aggregate GitHub contribution data; no dependencies."""
from __future__ import annotations

import argparse
import json
import math
import os
from datetime import date, timedelta
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree

QUERY = """query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""
ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "assets" / "contributions"


def fetch(login: str, token: str) -> dict:
    req = Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-activity",
        },
    )
    with urlopen(req, timeout=35) as response:
        payload = json.load(response)
    if payload.get("errors") or not payload.get("data", {}).get("user"):
        raise RuntimeError("GitHub GraphQL request did not return the contribution collection")
    return payload["data"]["user"]["contributionsCollection"]


def streaks(days: dict[date, int]) -> tuple[int, int]:
    if not days:
        return 0, 0
    first, last = min(days), max(days)
    current = longest = run = 0
    d = first
    while d <= last:
        run = run + 1 if days.get(d, 0) > 0 else 0
        longest = max(longest, run)
        d += timedelta(days=1)
    # A zero on the final calendar day does not break yesterday's ongoing streak.
    d = last if days[last] > 0 else last - timedelta(days=1)
    while days.get(d, 0) > 0:
        current += 1
        d -= timedelta(days=1)
    return current, longest


def svg(title: str, width: int, height: int, body: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img"><title>{escape(title)}</title>'
            f'<rect x="1" y="1" width="{width-2}" height="{height-2}" rx="12" fill="#0d1117" stroke="#334155"/>'
            f'<g font-family="monospace">{body}</g></svg>\n')


def txt(x: int, y: int, value: str, size: int = 13, color: str = "#b6c2d1",
        anchor: str = "start", weight: str = "normal") -> str:
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(value)}</text>')


def metric_card(title: str, metrics: list[tuple[str, int]], subtitle: str) -> str:
    body = txt(18, 30, title, 17, "#22d3ee", weight="bold")
    for i, (label, value) in enumerate(metrics):
        y = 58 + i * 25
        body += txt(18, y, label, 13) + txt(312, y, f"{value:,}", 15, "#c4b5fd", "end", "bold")
    body += txt(18, 185, subtitle, 10, "#94a3b8")
    return svg(title, 330, 200, body)


def skyline(weeks: list[dict], total: int) -> str:
    # Each bar is one calendar day. Front/top/side polygons give an isometric footprint.
    body = txt(22, 31, "CONTRIBUTION SKYLINE", 18, "#22d3ee", weight="bold")
    body += txt(22, 53, f"{total:,} contributions · past year", 12)
    colors = [("#172334", "#263348", "#1d293b"), ("#312e81", "#6557cb", "#423d96"),
              ("#4c1d95", "#a78bfa", "#6d28d9"), ("#0e7490", "#67e8f9", "#0891b2")]
    cells = []
    for w, week in enumerate(weeks):
        for day in week["contributionDays"]:
            d = date.fromisoformat(day["date"])
            dow = (d.weekday() + 1) % 7
            n = day["contributionCount"]
            cells.append((w, dow, d, n))
    # Painter's order: back-to-front by projected ground depth.
    for w, dow, d, n in sorted(cells, key=lambda c: (c[0]*2+c[1]*8, c[0])):
        x = 23 + w*12 + (6-dow)*6
        y = 135 + w*2 + dow*8
        h = min(65, round(11 * math.log1p(n))) if n else 2
        tier = 0 if n == 0 else 1 if n <= 3 else 2 if n <= 10 else 3
        front, top, side = colors[tier]
        ty = y-h
        body += (f'<g><title>{d.isoformat()}: {n} contributions</title>'
                 f'<path d="M{x} {ty} l9 2 v{h} l-9 -2Z" fill="{front}"/>'
                 f'<path d="M{x+9} {ty+2} l6 -4 v{h} l-6 4Z" fill="{side}"/>'
                 f'<path d="M{x} {ty} l6 -4 9 2 -6 4Z" fill="{top}"/></g>')
    body += txt(22, 308, "One block = one day · height scales logarithmically", 11, "#94a3b8")
    if cells:
        body += txt(738, 308, str(max(c[2] for c in cells)), 11, "#94a3b8", "end")
    return svg("3D GitHub contribution skyline", 760, 325, body)


def generate(collection: dict) -> dict[str, str]:
    cal = collection["contributionCalendar"]
    weeks = cal["weeks"]
    days = {date.fromisoformat(day["date"]): day["contributionCount"]
            for week in weeks for day in week["contributionDays"]}
    current, longest = streaks(days)
    total = cal["totalContributions"]
    body = txt(18, 30, "Contribution streak", 17, "#22d3ee", weight="bold")
    body += txt(85, 67, "Current", 13, anchor="middle") + txt(245, 67, "Longest", 13, anchor="middle")
    body += txt(85, 112, str(current), 33, "#c4b5fd", "middle", "bold")
    body += txt(245, 112, str(longest), 33, "#67e8f9", "middle", "bold")
    body += txt(85, 135, "days", 12, anchor="middle") + txt(245, 135, "days", 12, anchor="middle")
    body += '<path d="M165 55V140" stroke="#334155"/>'
    body += txt(18, 185, "Past year · GitHub-visible activity", 10, "#94a3b8")
    return {
        "stats.svg": metric_card("GitHub statistics", [
            ("Contributions", total), ("Commits", collection["totalCommitContributions"]),
            ("Pull requests", collection["totalPullRequestContributions"]),
            ("Issues", collection["totalIssueContributions"]),
            ("PR reviews", collection["totalPullRequestReviewContributions"]),
        ], "Past year · GitHub-visible activity"),
        "streak.svg": svg("GitHub contribution streaks", 330, 200, body),
        "skyline.svg": skyline(weeks, total),
    }


def write_all(files: dict[str, str], output: Path) -> None:
    for content in files.values():
        ElementTree.fromstring(content)
    output.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        dest = output / name
        tmp = dest.with_suffix(".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(dest)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--login", default="sirimathxd")
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    if args.fixture:
        collection = json.loads(args.fixture.read_text(encoding="utf-8"))
    else:
        collection = fetch(args.login, os.environ["GITHUB_TOKEN"])
    write_all(generate(collection), args.output)


if __name__ == "__main__":
    main()
