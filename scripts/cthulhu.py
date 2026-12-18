#!/usr/bin/env python3
"""
Summon Cthulhu: turns a GitHub contribution calendar into an animated SVG.

A tentacle rises from the sea of R'lyeh, sweeps across the contribution grid
from left to right and devours every square with commits. The Great Old One
watches from the water. The squares slowly grow back, and the ritual repeats.

Usage:
    GITHUB_TOKEN=... python3 cthulhu.py --user Mental-Fox --out dist/cthulhu.svg
    python3 cthulhu.py --demo --out cthulhu-demo.svg      # random data, no token
"""
import argparse
import json
import os
import random
import urllib.request
from datetime import date, timedelta

# ---------- look & timing ----------
CELL, GAP = 11, 3
STEP = CELL + GAP
GRID_X, GRID_Y = 30, 52
SEA_Y = 222                      # water line
H = 320
CYCLE = 16.0                     # seconds per ritual
RISE, SWEEP = 2.0, 10.0          # tentacle rises for 2 s, sweeps for 10 s

BG = "#0d1117"
EMPTY = "#161b22"
LEVELS = {                       # eldritch greens
    "NONE": EMPTY,
    "FIRST_QUARTILE": "#123d2e",
    "SECOND_QUARTILE": "#1f6b4c",
    "THIRD_QUARTILE": "#35a872",
    "FOURTH_QUARTILE": "#7dffb8",
}

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount contributionLevel weekday date } }
      }
    }
  }
}
"""


def fetch(user, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": user}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GitHub API error: {data['errors']}")
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return cal["totalContributions"], [w["contributionDays"] for w in cal["weeks"]]


def demo_data():
    rnd = random.Random(7)
    start = date.today() - timedelta(days=364)
    start -= timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    weeks, total, d = [], 0, start
    while d <= date.today():
        week = []
        for _ in range(7):
            if d > date.today():
                break
            n = rnd.choice([0, 0, 0, 1, 2, 3, 5, 8, 13]) if rnd.random() < 0.7 else 0
            lvl = ("NONE" if n == 0 else "FIRST_QUARTILE" if n < 3 else
                   "SECOND_QUARTILE" if n < 6 else "THIRD_QUARTILE" if n < 10 else "FOURTH_QUARTILE")
            week.append({"contributionCount": n, "contributionLevel": lvl,
                         "weekday": (d.weekday() + 1) % 7, "date": d.isoformat()})
            total += n
            d += timedelta(days=1)
        weeks.append(week)
    return total, weeks


def tentacle_path():
    """Tapered, S-curved tentacle; base at (0,0), tip near (0,-190)."""
    return ("M -10,0 C -16,-48 8,-82 -3,-122 C -10,-150 5,-172 1,-192 "
            "C 0,-197 4,-198 5,-192 C 7,-172 4,-150 7,-122 C 16,-82 0,-48 10,0 Z")


def suckers():
    pts = [(6, -30, 3.2), (3, -55, 2.9), (-1, -80, 2.6), (2, -104, 2.3),
           (5, -128, 2.0), (4, -150, 1.7), (4, -170, 1.3)]
    return "".join(f'<circle cx="{x}" cy="{y}" r="{r}" class="sucker"/>' for x, y, r in pts)


def wave(width, y, amp, period):
    d = f"M -{period * 2},{y} "
    x = -period * 2
    while x < width + period * 2:
        d += f"q {period / 4},{-amp} {period / 2},0 t {period / 2},0 "
        x += period
    d += f"V {H} H -{period * 2} Z"
    return d


def build_svg(total, weeks):
    ncols = len(weeks)
    W = GRID_X * 2 + ncols * STEP - GAP
    dx = (ncols - 1) * STEP
    cx = W / 2                                  # Cthulhu's position
    pct = lambda s: f"{s / CYCLE * 100:.3f}%"

    # ---- cells ----
    cells = []
    for col, week in enumerate(weeks):
        for day in week:
            x = GRID_X + col * STEP
            y = GRID_Y + day["weekday"] * STEP
            fill = LEVELS.get(day["contributionLevel"], EMPTY)
            title = f'<title>{day["date"]}: {day["contributionCount"]}</title>'
            if day["contributionCount"] > 0:
                delay = RISE + col / max(ncols - 1, 1) * SWEEP - 0.3
                cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" '
                             f'fill="{fill}" class="c" style="animation-delay:{delay:.2f}s">{title}</rect>')
            else:
                cells.append(f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" fill="{fill}">{title}</rect>')

    style = f"""
    text {{ font-family: 'Fira Code', ui-monospace, Menlo, Consolas, monospace; }}
    .c {{ animation: eat {CYCLE}s infinite; }}
    @keyframes eat {{
      2%  {{ fill: #d9ffe9; }}
      5%, 68% {{ fill: {EMPTY}; opacity: .35; }}
    }}
    .reach {{ animation: reach {CYCLE}s infinite; }}
    @keyframes reach {{
      0%   {{ transform: translate(0px, 230px); animation-timing-function: ease-out; }}
      {pct(RISE)} {{ transform: translate(0px, 0px); animation-timing-function: linear; }}
      {pct(RISE + SWEEP)} {{ transform: translate({dx}px, 0px); animation-timing-function: ease-in; }}
      {pct(RISE + SWEEP + 2)} {{ transform: translate({dx}px, 230px); }}
      100% {{ transform: translate(0px, 230px); }}
    }}
    .wiggle {{ transform-box: fill-box; transform-origin: 50% 100%;
               animation: wiggle 1.6s ease-in-out infinite alternate; }}
    @keyframes wiggle {{ from {{ transform: rotate(-7deg); }} to {{ transform: rotate(6deg); }} }}
    .sucker {{ fill: #8fd9b6; opacity: .55; }}
    .bob {{ animation: bob 6s ease-in-out infinite; }}
    @keyframes bob {{ 50% {{ transform: translateY(7px); }} }}
    .eye {{ transform-box: fill-box; transform-origin: center;
            animation: blink {CYCLE / 2}s infinite, glow 3s ease-in-out infinite; }}
    @keyframes blink {{ 0%, 46%, 50%, 100% {{ transform: scaleY(1); }} 48% {{ transform: scaleY(.1); }} }}
    @keyframes glow {{ 50% {{ opacity: .55; }} }}
    .w1 {{ animation: drift 5s linear infinite; }}
    .w2 {{ animation: drift 8s linear infinite reverse; }}
    @keyframes drift {{ to {{ transform: translateX(-60px); }} }}
    .chant {{ animation: chant {CYCLE}s infinite; }}
    @keyframes chant {{ 0%, 10% {{ opacity: 0; }} 25%, 80% {{ opacity: .9; }} 95%, 100% {{ opacity: 0; }} }}
    .star {{ animation: tw 3s ease-in-out infinite alternate; }}
    @keyframes tw {{ from {{ opacity: .15; }} to {{ opacity: .8; }} }}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
    """

    rnd = random.Random(3)
    stars = "".join(
        f'<circle cx="{rnd.uniform(10, W - 10):.0f}" cy="{rnd.uniform(160, SEA_Y - 12):.0f}" '
        f'r="{rnd.choice([0.6, 0.8, 1.1])}" fill="#bfffe0" class="star" '
        f'style="animation-delay:{rnd.uniform(0, 3):.1f}s"/>' for _ in range(22))

    # Great Old One: wings, head dome, glowing eyes, face tentacles (mostly under water)
    cthulhu = f"""
    <g transform="translate({cx},{SEA_Y + 4})"><g class="bob">
      <path d="M -40,-40 C -90,-110 -150,-95 -175,-55 C -150,-70 -130,-62 -120,-45
               C -110,-62 -92,-60 -85,-40 C -75,-55 -60,-52 -50,-30 Z" fill="#0b1f1a" stroke="#1d4d3f" stroke-width="1.5"/>
      <path d="M 40,-40 C 90,-110 150,-95 175,-55 C 150,-70 130,-62 120,-45
               C 110,-62 92,-60 85,-40 C 75,-55 60,-52 50,-30 Z" fill="#0b1f1a" stroke="#1d4d3f" stroke-width="1.5"/>
      <path d="M -58,40 C -66,-30 -42,-92 0,-96 C 42,-92 66,-30 58,40 Z" fill="url(#skin)" stroke="#2a6b57" stroke-width="1.5"/>
      <path d="M -30,-70 C -20,-60 -26,-48 -18,-40 M 28,-74 C 20,-62 26,-50 16,-42" stroke="#2a6b57" stroke-width="2" fill="none" opacity=".7"/>
      <g filter="url(#glow)">
        <ellipse cx="-20" cy="-28" rx="9" ry="5" fill="#ffe066" class="eye"/>
        <ellipse cx="20" cy="-28" rx="9" ry="5" fill="#ffe066" class="eye"/>
      </g>
      <path d="M -26,-8 C -34,14 -18,22 -28,44 M -10,-6 C -14,16 -2,24 -10,46 M 10,-6 C 14,16 2,24 10,46 M 26,-8 C 34,14 18,22 28,44"
            stroke="#1f5c4a" stroke-width="7" stroke-linecap="round" fill="none"/>
    </g></g>"""

    tentacle = f"""
    <g clip-path="url(#aboveSea)">
      <g transform="translate({GRID_X + CELL / 2},{SEA_Y + 20})">
        <g class="reach"><g class="wiggle"><g transform="scale(1.55,1)">
          <path d="{tentacle_path()}" fill="url(#tent)" stroke="#2f8f6a" stroke-width="1"/>
          {suckers()}
        </g></g></g>
      </g>
    </g>"""

    sea = f"""
    <path class="w2" d="{wave(W + 120, SEA_Y - 2, 5, 60)}" fill="#0f3b33" opacity=".75"/>
    <path class="w1" d="{wave(W + 120, SEA_Y + 3, 6, 60)}" fill="url(#sea)"/>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">
  <title>The Great Old One devours {total} contributions</title>
  <defs>
    <style>{style}</style>
    <clipPath id="aboveSea"><rect x="0" y="0" width="{W}" height="{SEA_Y + 4}"/></clipPath>
    <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#14524a"/><stop offset=".35" stop-color="#0b2a28"/><stop offset="1" stop-color="{BG}"/>
    </linearGradient>
    <linearGradient id="tent" x1="0" y1="1" x2="0" y2="0">
      <stop offset="0" stop-color="#0f3d31"/><stop offset="1" stop-color="#3fbf8a"/>
    </linearGradient>
    <radialGradient id="skin" cx=".5" cy=".3" r=".8">
      <stop offset="0" stop-color="#2b6b58"/><stop offset="1" stop-color="#0d2620"/>
    </radialGradient>
    <radialGradient id="fog" cx=".5" cy="1" r=".7">
      <stop offset="0" stop-color="#1f6b4c" stop-opacity=".35"/><stop offset="1" stop-color="#1f6b4c" stop-opacity="0"/>
    </radialGradient>
    <filter id="glow" x="-1" y="-1" width="3" height="3">
      <feGaussianBlur stdDeviation="3" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
  </defs>

  <rect width="{W}" height="{H}" rx="12" fill="{BG}"/>
  <rect y="120" width="{W}" height="{SEA_Y - 100}" fill="url(#fog)"/>
  {stars}

  <text x="{GRID_X}" y="32" fill="#7dffb8" font-size="14" font-weight="600">{total} commits offered to the Great Old One this year</text>
  <text x="{W - GRID_X}" y="32" fill="#35a872" font-size="11" text-anchor="end" opacity=".8">R'lyeh · {date.today().year}</text>

  <g>{''.join(cells)}</g>

  {cthulhu}
  {tentacle}
  {sea}

  <text x="{cx}" y="{H - 22}" fill="#7dffb8" font-size="13" font-style="italic" text-anchor="middle" class="chant">Ph'nglui mglw'nafh Cthulhu R'lyeh wgah'nagl fhtagn</text>
</svg>
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER", "Mental-Fox"))
    ap.add_argument("--out", default="dist/cthulhu.svg")
    ap.add_argument("--demo", action="store_true", help="random data, no API call")
    a = ap.parse_args()

    if a.demo:
        total, weeks = demo_data()
    else:
        token = os.environ.get("GITHUB_TOKEN")
        if not token:
            raise SystemExit("GITHUB_TOKEN is not set")
        total, weeks = fetch(a.user, token)

    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write(build_svg(total, weeks))
    print(f"Summoned: {a.out} ({total} contributions, {len(weeks)} weeks)")


if __name__ == "__main__":
    main()
