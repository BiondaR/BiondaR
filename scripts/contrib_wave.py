"""Draw the last year of GitHub contributions as a neon time series,
with the pixel alien surfing along it. Writes a dark and a light SVG.

Usage (in the GitHub Action):
    GITHUB_TOKEN=... GH_LOGIN=biondarozin python scripts/contrib_wave.py --out-dir assets
Local preview with fake data:
    python scripts/contrib_wave.py --out-dir /tmp/preview --demo
Standard library only.
"""

import argparse
import json
import math
import os
import random
import urllib.request
from datetime import date, timedelta

W, H = 900, 200
PAD_X, TOP, BASE = 40, 46, 168  # curve lives between TOP and BASE

THEMES = {
    "dark": {
        "line": "#ff2bd6", "line2": "#2bf6ff", "fill_top": "#ff2bd6",
        "text": "#f2e6ff", "muted": "#a58cc4", "blur": 3, "fill_op": 0.35,
        "alien": "#ff2bd6", "antenna": "#fff72b", "board": "#ff8a00", "board2": "#ffd27a",
    },
    "light": {
        "line": "#c8009a", "line2": "#0089a3", "fill_top": "#c8009a",
        "text": "#2a0040", "muted": "#6b5a80", "blur": 1.5, "fill_op": 0.22,
        "alien": "#e0109f", "antenna": "#e06a00", "board": "#ff8a00", "board2": "#b85a00",
    },
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    cal = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    return [(d["date"], d["contributionCount"]) for d in days], cal["totalContributions"]


def demo():
    random.seed(7)
    start = date.today() - timedelta(days=364)
    days = []
    for i in range(365):
        burst = 6 * math.exp(-((i - 250) / 25) ** 2) + 3 * math.exp(-((i - 90) / 15) ** 2)
        c = max(0, int(random.gauss(1.5 + burst, 2)))
        days.append(((start + timedelta(days=i)).isoformat(), c))
    return days, sum(c for _, c in days)


def series(days, window=7, step=3):
    counts = [c for _, c in days]
    smooth = []
    for i in range(len(counts)):
        chunk = counts[max(0, i - window + 1): i + 1]
        smooth.append(sum(chunk) / len(chunk))
    idx = list(range(0, len(smooth), step))
    if idx[-1] != len(smooth) - 1:
        idx.append(len(smooth) - 1)
    vals = [math.sqrt(smooth[i]) for i in idx]  # sqrt keeps one huge day from flattening the rest
    peak = max(vals) or 1.0
    n = len(vals)
    pts = []
    for k, v in enumerate(vals):
        x = PAD_X + k * (W - 2 * PAD_X) / (n - 1)
        y = BASE - (BASE - TOP) * (v / peak) * 0.9 - 4
        pts.append((x, y))
    return pts, [days[i][0] for i in idx]


def smooth_path(pts):
    """Catmull-Rom through the points, written as cubic Beziers."""
    d = [f"M{pts[0][0]:.1f},{pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0 = pts[i - 1] if i > 0 else pts[i]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[i + 2] if i + 2 < len(pts) else p2
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.1f},{c1[1]:.1f} {c2[0]:.1f},{c2[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}")
    return " ".join(d)


def month_ticks(dates, pts):
    ticks, seen = [], set()
    for (x, _), ds in zip(pts, dates):
        y, m, _ = ds.split("-")
        if (y, m) not in seen:
            seen.add((y, m))
            ticks.append((x, date(int(y), int(m), 1).strftime("%b").lower()))
    return ticks[1:]  # first one is usually a partial month


def alien(t):
    a, ant, b1, b2 = t["alien"], t["antenna"], t["board"], t["board2"]
    return f"""
        <g filter="url(#hueFast)">
          <rect x="24" y="0" width="8" height="8" fill="{ant}"/><rect x="64" y="0" width="8" height="8" fill="{ant}"/>
          <rect x="24" y="8" width="8" height="8" fill="{a}"/><rect x="64" y="8" width="8" height="8" fill="{a}"/>
          <rect x="16" y="16" width="64" height="8" fill="{a}"/><rect x="8" y="24" width="80" height="40" fill="{a}"/>
          <g fill="{a}">
            <rect x="8" y="64" width="8" height="8"/><rect x="24" y="64" width="8" height="8"/><rect x="40" y="64" width="8" height="8"/>
            <rect x="56" y="64" width="8" height="8"/><rect x="72" y="64" width="8" height="8"/>
            <animateTransform attributeName="transform" type="translate" values="0 0;4 0;0 0" dur="0.5s" repeatCount="indefinite"/>
          </g>
          <rect x="-8" y="72" width="112" height="8" fill="{b1}"/><rect x="0" y="80" width="96" height="4" fill="{b2}"/>
        </g>
        <rect x="24" y="32" width="16" height="16" fill="#ffffff"/><rect x="56" y="32" width="16" height="16" fill="#ffffff"/>
        <g fill="#120018">
          <rect x="28" y="38" width="8" height="8"/><rect x="60" y="38" width="8" height="8"/>
          <animateTransform attributeName="transform" type="translate" values="-4 0;4 0;-4 0" dur="2s" repeatCount="indefinite"/>
        </g>
        <rect x="40" y="52" width="16" height="6" fill="#120018"/>"""


def render(pts, dates, total, t):
    curve = smooth_path(pts)
    area = f"{curve} L{pts[-1][0]:.1f},{BASE} L{pts[0][0]:.1f},{BASE} Z"
    ticks = "".join(
        f'<text x="{x:.1f}" y="{BASE + 20}" text-anchor="middle">{label}</text>' for x, label in month_ticks(dates, pts)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
  <defs>
    <path id="curve" d="{curve}"/>
    <linearGradient id="area" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{t['fill_top']}" stop-opacity="{t['fill_op']}"/>
      <stop offset="1" stop-color="{t['fill_top']}" stop-opacity="0"/>
    </linearGradient>
    <filter id="glow" x="-5%" y="-50%" width="110%" height="200%">
      <feGaussianBlur stdDeviation="{t['blur']}" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="hue" x="0" y="0" width="100%" height="100%">
      <feColorMatrix type="hueRotate" values="0">
        <animate attributeName="values" from="0" to="360" dur="6s" repeatCount="indefinite"/>
      </feColorMatrix>
    </filter>
    <filter id="hueFast" x="-10%" y="-10%" width="120%" height="120%">
      <feColorMatrix type="hueRotate" values="0">
        <animate attributeName="values" from="360" to="0" dur="2.5s" repeatCount="indefinite"/>
      </feColorMatrix>
    </filter>
  </defs>

  <g font-family="'Courier New', ui-monospace, Menlo, monospace">
    <text x="{PAD_X}" y="22" font-size="14" fill="{t['text']}">my last year on GitHub, as a time series</text>
    <text x="{W - PAD_X}" y="22" font-size="14" fill="{t['text']}" text-anchor="end"><tspan font-weight="bold">{total}</tspan> contributions</text>
    <g font-size="11" fill="{t['muted']}">{ticks}</g>
  </g>

  <g filter="url(#hue)">
    <path d="{area}" fill="url(#area)"/>
    <use xlink:href="#curve" fill="none" stroke="{t['line']}" stroke-width="3" stroke-linecap="round" filter="url(#glow)"/>
    <line x1="{PAD_X}" y1="{BASE}" x2="{W - PAD_X}" y2="{BASE}" stroke="{t['line2']}" stroke-width="1" stroke-dasharray="2 6" opacity="0.6"/>
  </g>

  <!-- the alien surfs the year, left to right -->
  <g>
    <animateMotion dur="14s" repeatCount="indefinite" rotate="0"><mpath xlink:href="#curve"/></animateMotion>
    <animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.04;0.96;1" dur="14s" repeatCount="indefinite"/>
    <g transform="scale(0.42) translate(-48,-84)">{alien(t)}
    </g>
  </g>
</svg>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default="assets")
    ap.add_argument("--demo", action="store_true", help="fake data, for local previews")
    args = ap.parse_args()

    if args.demo:
        days, total = demo()
    else:
        days, total = fetch(os.environ["GH_LOGIN"], os.environ["GITHUB_TOKEN"])

    pts, dates = series(days)
    os.makedirs(args.out_dir, exist_ok=True)
    for name, theme in THEMES.items():
        path = os.path.join(args.out_dir, f"contrib-wave-{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(render(pts, dates, total, theme))
        print("wrote", path)


if __name__ == "__main__":
    main()
