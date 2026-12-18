import json
import math
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "Mental-Fox")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUTPUT_PATH = os.environ.get("OUTPUT_PATH", "cthulhu.svg")

GRAPHQL_QUERY = """
query($userName: String!) {
  user(login: $userName) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
            weekday
          }
        }
      }
    }
  }
}
"""

# Палитра Р'льеха: от бездны до изумрудного свечения
LEVEL_COLORS = [
    "#161B22",  # 0 коммитов
    "#0E4429",  # мало
    "#196C4A",  # средне
    "#26A669",  # много
    "#39FF9E",  # максимум
]


def fetch_contributions(username: str, token: str):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": GRAPHQL_QUERY, "variables": {"userName": username}}).encode("utf-8"),
        headers={
            "Authorization": f"bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "cthulhu-commit-devourer",
        },
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    calendar = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return calendar["totalContributions"], calendar["weeks"]


def get_level(count: int, max_count: int) -> int:
    if count == 0:
        return 0
    if max_count <= 4:
        return min(count, 4)
    ratio = count / max_count
    if ratio <= 0.25:
        return 1
    if ratio <= 0.50:
        return 2
    if ratio <= 0.75:
        return 3
    return 4


def get_awakening_status(recent_7_days: int):
    if recent_7_days == 0:
        return "DREAMING IN R'LYEH", 0.35
    if recent_7_days < 10:
        return "STIRRING IN THE DEEP", 0.65
    return "THE GREAT OLD ONE AWAKENS", 1.0


def build_svg(total: int, weeks: list) -> str:
    width = 880
    height = 240
    cell_size = 12
    cell_gap = 3
    step = cell_size + cell_gap

    # Центрируем сетку по горизонтали
    num_weeks = len(weeks)
    grid_w = num_weeks * step - cell_gap
    offset_x = (width - grid_w) / 2
    offset_y = 48

    # Считаем максимум коммитов и активность за последние 7 дней
    all_days = [d for w in weeks for d in w["contributionDays"]]
    max_count = max((d["contributionCount"] for d in all_days), default=1)
    recent_7 = sum(d["contributionCount"] for d in all_days[-7:])
    status_text, eye_opacity = get_awakening_status(recent_7)

    # Генерируем квадратики коммитов
    cells_svg = []
    devour_index = 0
    for w_idx, week in enumerate(weeks):
        for day in week["contributionDays"]:
            count = day["contributionCount"]
            level = get_level(count, max_count)
            x = offset_x + w_idx * step
            y = offset_y + day["weekday"] * step
            color = LEVEL_COLORS[level]

            # Активные коммиты в нижней части сетки "поглощаются" щупальцами
            extra_class = ""
            style_delay = ""
            if level >= 2 and (w_idx % 3 == 0 or day["weekday"] >= 4):
                delay = (devour_index * 0.45) % 6.0
                extra_class = ' class="devoured"'
                style_delay = f' style="animation-delay: {delay:.2f}s;"'
                devour_index += 1

            cells_svg.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{cell_size}" height="{cell_size}" '
                f'rx="2.5" ry="2.5" fill="{color}"{extra_class}{style_delay} />'
            )

    # Рунические засечки по кругу на фоне
    ticks_svg = []
    cx, cy, r = width / 2, 115, 92
    for i in range(24):
        angle = math.radians(i * 15)
        x1 = cx + (r - 5) * math.cos(angle)
        y1 = cy + (r - 5) * math.sin(angle)
        x2 = cx + (r + 3) * math.cos(angle)
        y2 = cy + (r + 3) * math.sin(angle)
        ticks_svg.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="#2E8B57" stroke-width="1" opacity="0.45" />'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <defs>
    <radialGradient id="abyssGlow" cx="50%" cy="65%" r="55%">
      <stop offset="0%" stop-color="#13382C" stop-opacity="0.85" />
      <stop offset="60%" stop-color="#0D1117" stop-opacity="0.95" />
      <stop offset="100%" stop-color="#090D12" stop-opacity="1" />
    </radialGradient>

    <linearGradient id="tentacleGrad" x1="0%" y1="100%" x2="0%" y2="0%">
      <stop offset="0%" stop-color="#0B221B" />
      <stop offset="65%" stop-color="#1A5C45" />
      <stop offset="100%" stop-color="#39FF9E" />
    </linearGradient>

    <filter id="eldritchGlow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.5" result="blur" />
      <feMerge>
        <feMergeNode in="blur" />
        <feMergeNode in="SourceGraphic" />
      </feMerge>
    </filter>
  </defs>

  <style>
    .bg-text {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      fill: #58A68B;
      font-size: 11px;
      letter-spacing: 2px;
    }}
    .status-text {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      fill: #39FF9E;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 2.5px;
    }}
    .rune-ring {{
      transform-origin: {cx}px {cy}px;
      animation: spin 45s linear infinite;
    }}
    .eye-glow {{
      animation: pulseEye 3.6s ease-in-out infinite;
    }}
    .tentacle-left {{
      transform-origin: 180px 245px;
      animation: swayLeft 5.5s ease-in-out infinite;
    }}
    .tentacle-center {{
      transform-origin: 440px 245px;
      animation: swayCenter 6.8s ease-in-out infinite;
    }}
    .tentacle-right {{
      transform-origin: 700px 245px;
      animation: swayRight 5.2s ease-in-out infinite;
    }}
    .devoured {{
      animation: devour 6s ease-in-out infinite;
    }}

    @keyframes spin {{
      from {{ transform: rotate(0deg); }}
      to {{ transform: rotate(360deg); }}
    }}
    @keyframes pulseEye {{
      0%, 100% {{ opacity: {eye_opacity * 0.45:.2f}; }}
      50% {{ opacity: {eye_opacity:.2f}; }}
    }}
    @keyframes swayLeft {{
      0%, 100% {{ transform: rotate(-4deg) translateY(0px); }}
      50% {{ transform: rotate(6deg) translateY(-6px); }}
    }}
    @keyframes swayCenter {{
      0%, 100% {{ transform: rotate(3deg) translateY(2px); }}
      50% {{ transform: rotate(-5deg) translateY(-8px); }}
    }}
    @keyframes swayRight {{
      0%, 100% {{ transform: rotate(5deg) translateY(0px); }}
      50% {{ transform: rotate(-6deg) translateY(-7px); }}
    }}
    @keyframes devour {{
      0%, 70%, 100% {{ opacity: 1; }}
      82% {{ opacity: 0.12; fill: #39FF9E; }}
      90% {{ opacity: 0.9; }}
    }}
  </style>

  <!-- Фон бездны -->
  <rect width="{width}" height="{height}" rx="12" ry="12" fill="url(#abyssGlow)" stroke="#1E3A34" stroke-width="1" />

  <!-- Вращающийся рунический круг на фоне -->
  <g class="rune-ring" opacity="0.45">
    <circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#2E8B57" stroke-width="1" stroke-dasharray="6 4" />
    <circle cx="{cx}" cy="{cy}" r="{r - 12}" fill="none" stroke="#1E5641" stroke-width="1" />
    {''.join(ticks_svg)}
  </g>

  <!-- Глаза Ктулху в глубине -->
  <g class="eye-glow" filter="url(#eldritchGlow)">
    <path d="M 392 178 Q 410 166 426 180 Q 410 186 392 178 Z" fill="#39FF9E" />
    <path d="M 488 178 Q 470 166 454 180 Q 470 186 488 178 Z" fill="#39FF9E" />
    <circle cx="411" cy="177" r="2.2" fill="#090D12" />
    <circle cx="469" cy="177" r="2.2" fill="#090D12" />
  </g>

  <!-- Заголовок и статистика -->
  <text x="38" y="28" class="status-text">🐙 {status_text}</text>
  <text x="{width - 38}" y="28" text-anchor="end" class="bg-text">SACRIFICED: {total} COMMITS ({recent_7} IN 7D)</text>

  <!-- Сетка коммитов -->
  <g>
    {''.join(cells_svg)}
  </g>

  <!-- Щупальца, тянущиеся из бездны к коммитам -->
  <g fill="none" stroke="url(#tentacleGrad)" stroke-linecap="round" opacity="0.82">
    <path class="tentacle-left" d="M 155 245 C 140 195, 205 170, 190 120 C 182 95, 215 88, 224 102" stroke-width="9" />
    <path class="tentacle-center" d="M 440 248 C 460 205, 415 175, 445 128 C 458 106, 488 112, 478 130" stroke-width="10" />
    <path class="tentacle-right" d="M 715 245 C 735 195, 675 165, 695 118 C 705 94, 672 86, 662 102" stroke-width="9" />
  </g>

  <!-- Нижняя подпись -->
  <text x="{width / 2}" y="{height - 12}" text-anchor="middle" class="bg-text" opacity="0.7">
    PH'NGLUI MGLW'NAFH CTHULHU R'LYEH WGAH'NAGL FHTAGN
  </text>
</svg>
"""
    return svg


def main():
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is required")
    total, weeks = fetch_contributions(USERNAME, TOKEN)
    svg_content = build_svg(total, weeks)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        f.write(svg_content)
    print(f"Generated {OUTPUT_PATH} ({total} total commits)")


if __name__ == "__main__":
    main()
