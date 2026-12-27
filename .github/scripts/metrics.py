"""Generate the profile's three data images with only the Python standard library."""
import json
import os
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from xml.sax.saxutils import escape

DIST = Path(__file__).resolve().parents[2] / "dist"
LOGIN = "nyel-101"
QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def github(endpoint, data=None):
    headers = {"Authorization": "Bearer " + os.environ["GH_TOKEN"],
               "Accept": "application/vnd.github+json", "User-Agent": "nyel-101-profile"}
    if data:
        headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode() if data else None
    with urlopen(Request("https://api.github.com/" + endpoint, body, headers), timeout=40) as response:
        value = json.load(response)
    if isinstance(value, dict) and value.get("errors"):
        raise RuntimeError(value["errors"][0]["message"])
    return value


def load():
    repos = []
    page = 1
    while True:
        batch = github(f"users/{LOGIN}/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r["private"] and not r["fork"])
        if len(batch) < 100:
            break
        page += 1
    data = github("graphql", {"query": QUERY, "variables": {"login": LOGIN}})
    weeks = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    entries = {date.fromisoformat(d["date"]): d["contributionCount"]
               for w in weeks for d in w["contributionDays"]}
    # Pick the most recent 365 calendar dates even in leap years.
    end = max(entries)
    days = [entries[end - timedelta(days=i)] for i in reversed(range(365))]
    if not repos or any(type(n) is not int or n < 0 for n in days):
        raise ValueError("Incomplete profile data")
    return repos, days, end


def streaks(days):
    run = best = 0
    for n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    return run, best


def label(x, y, value, size=16, color="#ccc", anchor="start", bold=False):
    face = "Arial,Helvetica,sans-serif" if bold else "Consolas,monospace"
    weight = 700 if bold else 400
    return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" fill="{color}" '
            f'font-family="{face}" font-weight="{weight}" font-size="{size}">{escape(str(value))}</text>')


def panel(w, h, name, body):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img">
<title>{name}</title>
<style>
@keyframes sweep {{from{{transform:translateX(-180px)}}to{{transform:translateX({w}px)}}}}
@keyframes pulse {{50%{{opacity:.32}}}}
.sweep {{animation:sweep 6s linear infinite}} .pulse {{animation:pulse 3s ease-in-out infinite}}
@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}.sweep,.sweepLine{{opacity:0}}}}
</style>
<defs>
  <linearGradient id="beam"><stop stop-color="#eee" stop-opacity="0"/><stop offset="1" stop-color="#fff"/></linearGradient>
  <linearGradient id="area" x2="0" y2="1"><stop stop-color="#eee" stop-opacity=".32"/><stop offset="1" stop-color="#ccc" stop-opacity=".01"/></linearGradient>
</defs>
<rect width="100%" height="100%" fill="#0a0a0a"/>
<rect x=".5" y=".5" width="{w-1}" height="{h-1}" fill="none" stroke="#373737"/>
<rect class="sweep" width="175" height="2" fill="url(#beam)"/>
<circle cx="25" cy="30" r="4" class="pulse" fill="#fff"/>
{label(40,36,name,17,"#fff")}
<path d="M22 54H{w-22}" stroke="#333"/>
{body}
</svg>"""


def render(repos, days, end):
    run, best = streaks(days)
    body = label(22, 112, f"{sum(days):,}", 51, "#fff", bold=True)
    body += label(22, 138, "CONTRIBUTIONS / 365 DAYS", 15)
    body += label(22, 170, f"{len(repos)} public non-fork repos", 17)
    body += '<path d="M22 189H398M208 203V265" stroke="#333"/>'
    for x, n, caption in [(22, run, "Current streak"), (225, best, "Best in year")]:
        body += label(x, 231, f"{n} day" + ("s" if n != 1 else ""), 25, "#fff", bold=True)
        body += label(x, 259, caption, 16)
    yield "stats.svg", panel(420, 282, "GITHUB STATS", body)

    # Each non-fork public repo counts once, by GitHub's primary language field.
    langs = Counter(r["language"] for r in repos if r.get("language"))
    body = ""
    for i, (name, n) in enumerate(sorted(langs.items(), key=lambda p: (-p[1], p[0]))[:5]):
        y = 87 + i * 35
        body += label(22, y, name, min(17, 210/len(name)), "#eee")
        body += f'<rect x="165" y="{y-10}" width="184" height="8" fill="#252525"/>'
        body += f'<rect x="165" y="{y-10}" width="{184*n/max(langs.values()):.2f}" height="8" fill="#dcdcdc"/>'
        body += label(396, y, n, 17, "#fff", "end")
    body += label(22, 259, "Repos grouped by primary language", 15, "#aaa")
    yield "languages.svg", panel(420, 282, "TOP LANGUAGES", body)

    # 26 non-overlapping seven-day totals. Include the newest (possibly partial) day.
    totals = [sum(days[i:i+7]) for i in range(len(days)-182, len(days), 7)]
    peak = max(max(totals), 1)
    upper = ((peak + 1)//2)*2
    body = label(817, 36, end.isoformat(), 17, "#bbb", "end")
    for y, value in [(80, upper), (139, upper//2), (198, 0)]:
        body += label(72, y+5, f"{value:,}", 15, "#aaa", "end")
        body += f'<path d="M84 {y}H815" stroke="#333" stroke-dasharray="3 5"/>'
    pts = [(88 + 29*i, round(198 - 118*v/upper, 2)) for i, v in enumerate(totals)]
    line = "M" + " L".join(f"{x},{y}" for x, y in pts)
    body += f'<path d="{line}V198H88Z" fill="url(#area)"/>'
    body += f'<path d="{line}" fill="none" stroke="#f5f5f5" stroke-width="2.6" stroke-linejoin="round"/>'
    for i, (x, y) in enumerate(pts):
        body += f'<circle cx="{x}" cy="{y}" r="3" fill="#fff"/>'
        if i % 5 == 0:
            last = end - timedelta(days=7*(25-i))
            body += label(x, 229, last.strftime("%b %d"), 15, "#bbb", "middle")
    body += f'<circle cx="813" cy="{pts[-1][1]}" r="8" class="pulse" fill="none" stroke="#fff"/>'
    body += f'<path d="{line}" fill="none" stroke="#fff" stroke-width="5" class="sweepLine" stroke-dasharray="38 7000"><animate attributeName="stroke-dashoffset" values="38;-3300" dur="12s" repeatCount="indefinite"/></path>'
    yield "activity.svg", panel(846, 250, "WEEKLY CONTRIBUTIONS / 26 WEEKS", body)


def main():
    output = dict(render(*load()))
    for svg in output.values():
        ElementTree.fromstring(svg)
    DIST.mkdir(exist_ok=True)
    for name, svg in output.items():
        (DIST / name).write_text(svg + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
