#!/usr/bin/env python3
"""Regenerate the live profile graphics from GitHub data.

Writes:
  assets/highlights.svg         animated counters (apps, repos, live demos, contributions)
  assets/contribution-city.svg  animated 3D contribution city for the last year

Data comes from the GitHub GraphQL API through the `gh` CLI, which reads its
token from GH_TOKEN (the workflow passes the built-in GITHUB_TOKEN).

Environment:
  PROFILE_USER  GitHub login to read (default: AbdulRehman-Qasim)
  GH_BIN     path to the gh executable (default: gh)
"""
import colorsys
import datetime as dt
import json
import math
import os
import subprocess
import sys
from pathlib import Path

# ----------------------------------------------------------------- settings
USERNAME = os.environ.get("PROFILE_USER") or "AbdulRehman-Qasim"
GH_BIN = os.environ.get("GH_BIN", "gh")
PUBLISHED_APPS = 5                      # apps live on Huawei AppGallery + Google Play (update when you publish more)
DEMO_EXCLUDE_SUFFIXES = ("-privacy",)   # privacy-policy pages are not counted as live demos
ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
FONT = "'Segoe UI', -apple-system, 'Helvetica Neue', Arial, sans-serif"


# ----------------------------------------------------------------- GitHub data
def gql(query, **variables):
    cmd = [GH_BIN, "api", "graphql", "-f", f"query={query}"]
    for key, value in variables.items():
        cmd += ["-f", f"{key}={value}"]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if res.returncode != 0:
        sys.exit(f"gh api graphql failed: {res.stderr.strip()}")
    data = json.loads(res.stdout)
    if data.get("errors"):
        sys.exit(f"GraphQL errors: {data['errors']}")
    return data["data"]


def fetch():
    repos, after, created, calendar = [], None, None, None
    while True:
        cursor = f', after:"{after}"' if after else ""
        q = """query($login:String!){ user(login:$login){ createdAt
          repositories(first:100, privacy:PUBLIC, ownerAffiliations:OWNER%s){
            totalCount pageInfo{ hasNextPage endCursor } nodes{ name homepageUrl } }
          contributionsCollection{ contributionCalendar{ totalContributions
            weeks{ contributionDays{ date contributionCount contributionLevel weekday } } } } } }""" % cursor
        user = gql(q, login=USERNAME)["user"]
        if user is None:
            sys.exit(f"user {USERNAME} not found")
        created = user["createdAt"]
        calendar = calendar or user["contributionsCollection"]["contributionCalendar"]
        page = user["repositories"]
        repos += page["nodes"]
        total_repos = page["totalCount"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        after = page["pageInfo"]["endCursor"]

    # all-time contributions: one calendar-year window per year since the account was created
    now = dt.datetime.now(dt.timezone.utc)
    first_year = int(created[:4])
    parts = []
    for y in range(first_year, now.year + 1):
        start = created if y == first_year else f"{y}-01-01T00:00:00Z"
        end = now.strftime("%Y-%m-%dT%H:%M:%SZ") if y == now.year else f"{y}-12-31T23:59:59Z"
        parts.append(f'y{y}: contributionsCollection(from:"{start}", to:"{end}"){{ contributionCalendar{{ totalContributions }} }}')
    years = gql("query($login:String!){ user(login:$login){ %s } }" % " ".join(parts), login=USERNAME)["user"]
    all_time = sum(v["contributionCalendar"]["totalContributions"] for v in years.values())

    demos = sum(
        1 for r in repos
        if (r.get("homepageUrl") or "").strip() and not r["name"].lower().endswith(DEMO_EXCLUDE_SUFFIXES)
    )
    return {
        "repos": total_repos,
        "demos": demos,
        "all_time": all_time,
        "calendar": calendar,
        "updated": now.strftime("%Y-%m-%d"),
    }


# ----------------------------------------------------------------- highlights.svg
ICONS = {
    "phone": '<rect x="-9" y="-15" width="18" height="30" rx="4" fill="none" stroke="#00d4ff" stroke-width="2.2"/><rect x="-3" y="10" width="6" height="2" rx="1" fill="#00d4ff"/>',
    "repo": '<path d="M-11 -13 h16 a4 4 0 0 1 4 4 v24 h-16 a4 4 0 0 1 -4 -4z" fill="none" stroke="#00d4ff" stroke-width="2.2"/><path d="M-11 9 a4 4 0 0 1 4 -4 h16" fill="none" stroke="#00d4ff" stroke-width="2.2"/>',
    "globe": '<circle r="14" fill="none" stroke="#00d4ff" stroke-width="2.2"/><ellipse rx="6" ry="14" fill="none" stroke="#00d4ff" stroke-width="2"/><path d="M-14 0 h28" stroke="#00d4ff" stroke-width="2"/>',
    "bolt": '<path d="M3 -15 L-9 3 h8 l-3 12 L10 -3 h-8z" fill="#00d4ff"/>',
}


def highlights_svg(stats):
    CW, CH, GAP = 232, 120, 24
    LH, FS, DIGW = 48, 40, 25
    cards = []
    for i, (num, label, icon) in enumerate(stats):
        num = str(num)
        x0 = i * (CW + GAP) + 6
        perim = 2 * (CW + CH)
        nx = x0 + 70
        digits = []
        for k, ch in enumerate(num):
            d = int(ch)
            col = "".join(f'<text x="{nx + k * DIGW}" y="{70 + r * LH}" font-size="{FS}" font-weight="800" fill="#ffffff">{r % 10}</text>' for r in range(20))
            begin = 0.4 + i * 0.25 + k * 0.15
            digits.append(
                f'<g clip-path="url(#c{i})"><g>{col}'
                f'<animateTransform attributeName="transform" type="translate" values="0 0;0 -{(d + 10) * LH}" keyTimes="0;1" '
                f'calcMode="spline" keySplines=".15 .85 .25 1" dur="1.8s" begin="{begin:.2f}s" fill="freeze"/></g></g>'
            )
        cards.append(f'''
  <clipPath id="c{i}"><rect x="{x0 + 60}" y="{70 - FS + 2}" width="{len(num) * DIGW + 20}" height="{LH - 2}"/></clipPath>
  <g class="card" style="animation-delay:{i * 0.15:.2f}s">
    <rect x="{x0}" y="6" width="{CW}" height="{CH}" rx="18" fill="url(#cardbg)" stroke="#38bdf8" stroke-opacity=".22"/>
    <rect x="{x0}" y="6" width="{CW}" height="{CH}" rx="18" fill="none" stroke="url(#edge)" stroke-width="2" stroke-dasharray="90 {perim - 90}">
      <animate attributeName="stroke-dashoffset" values="{-i * 150};{-i * 150 - perim}" dur="5s" repeatCount="indefinite"/>
    </rect>
    <circle cx="{x0 + 36}" cy="56" r="22" fill="#00d4ff" fill-opacity=".08"/>
    <g transform="translate({x0 + 36} 56)">{ICONS[icon]}</g>
    {"".join(digits)}
    <text x="{x0 + 22}" y="106" font-size="13.5" font-weight="600" fill="#8ea3c7" letter-spacing=".3">{label}</text>
  </g>''')
    summary = ", ".join(f"{n} {label}" for n, label, _ in stats)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="132" viewBox="0 0 1000 132" font-family="{FONT}" role="img" aria-label="{summary}">
  <defs>
    <linearGradient id="cardbg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#0c1a2e"/>
      <stop offset="1" stop-color="#0b1030"/>
    </linearGradient>
    <linearGradient id="edge" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0" stop-color="#00d4ff"/>
      <stop offset="1" stop-color="#8b5cf6"/>
    </linearGradient>
    <style>
      .card {{ animation: up .8s ease-out both; }}
      @keyframes up {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    </style>
  </defs>{"".join(cards)}
</svg>
'''


# ----------------------------------------------------------------- contribution-city.svg
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}


def city_svg(calendar, updated):
    weeks = calendar["weeks"]
    nweeks = len(weeks)
    maxc = max([1] + [d["contributionCount"] for w in weeks for d in w["contributionDays"]])
    days = [d for w in weeks for d in w["contributionDays"]]
    first, last = days[0]["date"], days[-1]["date"]
    total = calendar["totalContributions"]

    WX, WY, DX, DY = 15.5, 4.0, -6.0, 7.0
    W, H, ox, oy = 1000, 460, 110.0, 120.0

    def pt(w, d, z=0.0):
        return (ox + w * WX + d * DX, oy + w * WY + d * DY - z)

    def color(week, level, shade):
        if level == 0:
            r, g, b = 0.16, 0.19, 0.27
        else:
            hue = (0.55 + week / max(1, nweeks) * 0.85) % 1.0
            r, g, b = colorsys.hls_to_rgb(hue, 0.42 + 0.08 * level, 0.85)
        return "#%02x%02x%02x" % tuple(int(max(0.0, min(1.0, v * shade)) * 255) for v in (r, g, b))

    def poly(points, fill):
        return '<polygon points="%s" fill="%s"/>' % (" ".join("%.1f,%.1f" % p for p in points), fill)

    groups = []
    for w, week in enumerate(weeks):
        parts = []
        for day in sorted(week["contributionDays"], key=lambda x: x["weekday"]):
            d, count, level = day["weekday"], day["contributionCount"], LEVELS.get(day["contributionLevel"], 0)
            h = 2.0 if count == 0 else 6.0 + 54.0 * math.sqrt(count / maxc)
            i = 0.08
            a, b, c, e = (w + i, d + i), (w + 1 - i, d + i), (w + 1 - i, d + 1 - i), (w + i, d + 1 - i)
            top = [pt(*a, h), pt(*b, h), pt(*c, h), pt(*e, h)]
            right = [pt(*b, h), pt(*c, h), pt(*c, 0), pt(*b, 0)]
            left = [pt(*e, h), pt(*c, h), pt(*c, 0), pt(*e, 0)]
            parts.append(poly(left, color(w, level, 0.62)) + poly(right, color(w, level, 0.8)) + poly(top, color(w, level, 1.05)))
        groups.append('<g class="wk" style="animation-delay:%.2fs">%s</g>' % (0.25 + w * 0.035, "".join(parts)))

    legend = "".join(
        '<rect x="%d" y="418" width="14" height="14" rx="3" fill="%s"/>' % (820 + k * 20, color(int(nweeks * 0.6), k, 1.0))
        for k in range(5)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="3D contribution graph for {USERNAME}: {total} contributions in the last year">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#050d1c"/>
      <stop offset="100%" stop-color="#0b1030"/>
    </linearGradient>
    <radialGradient id="glow">
      <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/>
    </radialGradient>
    <style>
      .wk {{ animation: rise 0.9s cubic-bezier(.2,.9,.3,1.2) both; }}
      @keyframes rise {{ from {{ opacity: 0; transform: translateY(40px); }} to {{ opacity: 1; transform: translateY(0); }} }}
      .tw {{ animation: tw 3s ease-in-out infinite; }}
      @keyframes tw {{ 0%,100% {{ opacity: .15; }} 50% {{ opacity: .9; }} }}
      .live {{ animation: tw 2s ease-in-out infinite; }}
      .t {{ font-family: {FONT}; }}
    </style>
  </defs>
  <rect width="{W}" height="{H}" rx="18" fill="url(#bg)"/>
  <ellipse cx="{W / 2}" cy="{H * 0.62}" rx="460" ry="190" fill="url(#glow)"/>
  <g fill="#9edcff">
    <circle class="tw" cx="80" cy="60" r="1.6"/><circle class="tw" cx="210" cy="30" r="1.2" style="animation-delay:1s"/>
    <circle class="tw" cx="930" cy="80" r="1.6" style="animation-delay:.5s"/><circle class="tw" cx="860" cy="40" r="1.1" style="animation-delay:2s"/>
    <circle class="tw" cx="520" cy="24" r="1.3" style="animation-delay:1.5s"/><circle class="tw" cx="60" cy="300" r="1.2" style="animation-delay:2.4s"/>
    <circle class="tw" cx="960" cy="330" r="1.4" style="animation-delay:.8s"/>
  </g>
  <text x="32" y="44" class="t" font-size="20" font-weight="700" fill="#e2ecff">Contribution City</text>
  <text x="32" y="66" class="t" font-size="13" fill="#7d8fb3">{total} contributions in the last year  •  {first} → {last}</text>
  <circle cx="38" cy="425" r="4" fill="#22c55e" class="live"/>
  <text x="50" y="430" class="t" font-size="12" fill="#7d8fb3">Live  •  updated {updated}</text>
  {"".join(groups)}
  <text x="760" y="430" class="t" font-size="12" fill="#7d8fb3">Less</text>
  {legend}
  <text x="926" y="430" class="t" font-size="12" fill="#7d8fb3">More</text>
</svg>
'''


# ----------------------------------------------------------------- main
def main():
    data = fetch()
    stats = [
        (PUBLISHED_APPS, "Published Apps", "phone"),
        (data["repos"], "Public Repositories", "repo"),
        (data["demos"], "Live Web Demos", "globe"),
        (data["all_time"], "Total Contributions", "bolt"),
    ]
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / "highlights.svg").write_text(highlights_svg(stats), encoding="utf-8", newline="\n")
    (ASSETS / "contribution-city.svg").write_text(city_svg(data["calendar"], data["updated"]), encoding="utf-8", newline="\n")
    print(f"repos={data['repos']} demos={data['demos']} all_time={data['all_time']} "
          f"last_year={data['calendar']['totalContributions']} updated={data['updated']}")


if __name__ == "__main__":
    main()
