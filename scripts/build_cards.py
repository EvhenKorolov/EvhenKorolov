"""Draw the profile artwork (SVG) from public GitHub data.

Standard library only. Needs GITHUB_TOKEN; TZ sets the time zone of the "when I code" chart.
Usage: python scripts/build_cards.py
"""
import json
import math
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path

LOGIN = os.environ.get("PROFILE_LOGIN", "EvhenKorolov")
SKIP_REPOS = {"fricker12", LOGIN}       # generated reports, not code
WEEKS = 26
W = 840
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
OUT = Path(__file__).resolve().parent.parent / "assets"

BG, INK, MUTED, GRID = "#14102a", "#f6f3ff", "#b3abd0", "#352c5c"
VIOLET, PINK, ORANGE, CYAN = "#8b5cf6", "#ec4899", "#fb923c", "#22d3ee"
# Low to high: one direction from dark to light, so the level reads without hue.
HEAT = ["#5b2fc4", "#a02fc0", "#e0408f", "#fb7a55", "#ffc65c"]
# Fixed colour per language: a change in ranking never repaints the chart.
LANGS = {"JavaScript": "#338ced", "Rust": "#e76624", "CSS": "#00a888", "Python": "#d28e05", "HTML": "#e24d8b"}
OTHER = "#7d769b"

PROJECTS = [
    ("EcoFlowDesk", ["EcoFlow power stations on the", "Windows taskbar: charts, history"], "Rust", (CYAN, VIOLET)),
    ("RaportKontrol", ["Reports, statements and orders", "tracked against their deadlines"], "Rust, Tauri", (PINK, ORANGE)),
    ("MGRS-Converter", ["SK-42, WGS-84, MGRS and UTM", "coordinates, shown on a map"], "Rust, Tauri", (VIOLET, PINK)),
    ("air-monitor", ["Live air-raid alert map of Ukraine", "as a Telegram Mini App"], "JavaScript", (ORANGE, PINK)),
]

PROFILE = """query($login:String!){user(login:$login){id createdAt
  contributionsCollection{contributionCalendar{totalContributions
    weeks{contributionDays{date contributionCount}}}}
  repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
    nodes{name pushedAt languages(first:20,orderBy:{field:SIZE,direction:DESC}){
      edges{size node{name}}}}}}}"""
COMMITS = """query($login:String!,$repo:String!,$id:ID!,$since:GitTimestamp!,$after:String){
  repository(owner:$login,name:$repo){defaultBranchRef{target{... on Commit{
    history(first:100,since:$since,author:{id:$id},after:$after){
      nodes{authoredDate} pageInfo{hasNextPage endCursor}}}}}}}"""


def api(query, **variables):
    body = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", body, {
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Content-Type": "application/json", "User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.load(resp)
    if data.get("errors"):
        raise SystemExit(f"GitHub API error: {data['errors']}")
    return data["data"]


def commit_times(user):
    """Local times of the owner's commits over the past year, public repositories only."""
    since = (datetime.now(timezone.utc) - timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%SZ")
    times = []
    for repo in user["repositories"]["nodes"]:
        if repo["name"] in SKIP_REPOS or (repo["pushedAt"] or "") < since:
            continue
        after = None
        while True:
            ref = api(COMMITS, login=LOGIN, repo=repo["name"], id=user["id"], since=since,
                      after=after)["repository"]["defaultBranchRef"]
            if not ref:
                break
            history = ref["target"]["history"]
            times += [datetime.fromisoformat(n["authoredDate"].replace("Z", "+00:00")).astimezone()
                      for n in history["nodes"]]
            if not history["pageInfo"]["hasNextPage"]:
                break
            after = history["pageInfo"]["endCursor"]
    return times


def text(x, y, value, size, fill=INK, weight=400, anchor="start", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" font-weight="{weight}" '
            f'text-anchor="{anchor}" {extra}>{escape(str(value))}</text>')


def gradient(name, *colors, vertical=False):
    stops = "".join(f'<stop offset="{i / (len(colors) - 1):.2f}" stop-color="{c}"/>' for i, c in enumerate(colors))
    return f'<linearGradient id="{name}" x2="{0 if vertical else 1}" y2="{1 if vertical else 0}">{stops}</linearGradient>'


def glow(name, color, opacity=.5):
    return (f'<radialGradient id="{name}"><stop stop-color="{color}" stop-opacity="{opacity}"/>'
            f'<stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>')


def svg(width, height, desc, body, defs="", css="", edge=(VIOLET, PINK, ORANGE)):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="{escape(desc)}" font-family="{FONT}"><style>{css}'
            '@media(prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
            f'<defs>{gradient("edge", *edge)}{defs}<clipPath id="card"><rect width="{width}" height="{height}" rx="18"/>'
            f'</clipPath></defs><g clip-path="url(#card)"><rect width="{width}" height="{height}" fill="{BG}"/>'
            + "".join(body) + f'</g><rect x="1" y="1" width="{width - 2}" height="{height - 2}" rx="17" fill="none" '
            'stroke="url(#edge)" stroke-width="1.5" stroke-opacity=".8"/></svg>\n')


def header():
    css = ("@keyframes a{to{transform:translate(120px,40px) scale(1.25)}}@keyframes b{to{transform:translate(-140px,-30px) scale(1.15)}}"
           "@keyframes w{to{transform:translateX(-420px)}}@keyframes s{50%{opacity:.15}}"
           "@keyframes r{0%,3%{opacity:0;transform:translateY(12px)}7%,30%{opacity:1;transform:none}34%,100%{opacity:0;transform:translateY(-12px)}}"
           ".a{animation:a 9s ease-in-out infinite alternate}.b{animation:b 11s ease-in-out infinite alternate}"
           ".w{animation:w 12s linear infinite}.s{animation:s 3s ease-in-out infinite}"
           ".r{opacity:0;animation:r 12s infinite}.r0{opacity:1}"
           "@media(prefers-reduced-motion:reduce){.r{opacity:0}.r0{opacity:1}}")
    defs = (glow("g1", VIOLET, .95) + glow("g2", PINK, .8) + glow("g3", CYAN, .6) + glow("g4", ORANGE, .75)
            + gradient("wave1", PINK, ORANGE) + gradient("wave2", VIOLET, CYAN)
            + '<linearGradient id="name" gradientUnits="userSpaceOnUse" x1="0" x2="840" spreadMethod="reflect">'
              '<stop stop-color="#fff"/><stop offset=".35" stop-color="#ffd0ea"/><stop offset=".6" stop-color="#ffe2b8"/><stop offset="1" stop-color="#bff4ff"/>'
              '<animateTransform attributeName="gradientTransform" type="translate" from="0" to="1680" dur="10s" repeatCount="indefinite"/></linearGradient>')
    body = ['<ellipse class="a" cx="130" cy="50" rx="290" ry="190" fill="url(#g1)"/>',
            '<ellipse class="b" cx="720" cy="60" rx="300" ry="190" fill="url(#g2)"/>',
            '<ellipse class="a" cx="430" cy="250" rx="290" ry="160" fill="url(#g3)"/>',
            '<ellipse class="b" cx="820" cy="250" rx="230" ry="160" fill="url(#g4)"/>']
    for i in range(34):
        x, y = (i * 197 + 31) % 830, (i * 89 + 17) % 170
        body.append(f'<circle class="s" cx="{x}" cy="{y}" r="{1 + i % 3 * .5}" fill="#fff" opacity=".7" style="animation-delay:-{i % 7 * .5}s"/>')
    for fill, base, amp, sec, opacity in (("wave2", 214, 17, 16, .55), ("wave1", 228, 13, 10, .7)):
        path = f"M0 {base}" + "".join(f" q105 {-amp * 2} 210 0 t210 0" for _ in range(3)) + " V260 H0 Z"
        body.append(f'<path class="w" style="animation-duration:{sec}s" d="{path}" fill="url(#{fill})" opacity="{opacity}"/>')
    body.append(text(W / 2, 106, "J. L. King", 64, "url(#name)", 800, "middle", 'letter-spacing="-1"'))
    for i, line in enumerate(("Software developer", "Python, 1C and Rust", "Desktop apps, Telegram bots, automation")):
        body.append(text(W / 2, 148, line, 21, INK, 500, "middle", f'class="r r{i}" style="animation-delay:{i * 4 - .84:.2f}s"'))
    return svg(W, 260, "J. L. King, software developer: Python, 1C and Rust", body, defs, css)


def best_streak(days):
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    return best


def shade(color, k):
    return "#" + "".join(f"{int(int(color[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


def calendar(user, days):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-WEEKS:]
    peak = max((d["contributionCount"] for w in weeks for d in w["contributionDays"]), default=0) or 1
    a, b, ox, oy = 14.5, 7.25, 134, 108
    css = "@keyframes u{from{opacity:0;transform:translateY(-26px)}}.c{animation:u .6s ease-out backwards}"
    body = ['<circle cx="620" cy="330" r="330" fill="url(#g1)"/><circle cx="120" cy="60" r="230" fill="url(#g2)"/>',
            text(28, 42, "Contribution skyline", 19, weight=700), text(28, 64, f"last {WEEKS} weeks", 13, MUTED)]
    for wi, week in enumerate(weeks):
        for d in week["contributionDays"]:
            n = d["contributionCount"]
            di = (date.fromisoformat(d["date"]).weekday() + 1) % 7
            x, y = ox + (wi - di) * a, oy + (wi + di) * b
            # Square root keeps quiet days visible beside a record day.
            level = math.sqrt(n / peak)
            h = 6 + 74 * level if n else 2
            color = HEAT[min(4, int(level * 5))] if n else "#2a2150"
            p, q = a - .8, b - .4
            body.append(
                f'<g{f""" class="c" style="animation-delay:{wi * .04:.2f}s" """ if n else ""}>'
                f'<path d="M{x - p:.1f} {y - h:.1f}l{p:.1f} {q:.1f}v{h:.1f}l{-p:.1f} {-q:.1f}z" fill="{shade(color, .72)}"/>'
                f'<path d="M{x + p:.1f} {y - h:.1f}l{-p:.1f} {q:.1f}v{h:.1f}l{p:.1f} {-q:.1f}z" fill="{shade(color, .5)}"/>'
                f'<path d="M{x:.1f} {y - h - q:.1f}l{p:.1f} {q:.1f}l{-p:.1f} {q:.1f}l{-p:.1f} {-q:.1f}z" fill="{color}"/></g>')
    active = sum(d["contributionCount"] > 0 for d in days[-30:])
    top = max(days, key=lambda d: d["contributionCount"])
    when = date.fromisoformat(top["date"])
    stats = [(cal["totalContributions"], "contributions in a year", ORANGE), (best_streak(days), "days, best streak", PINK),
             (active, "active days of last 30", CYAN), (top["contributionCount"], f"busiest day, {when:%b} {when.day}", "#a78bfa")]
    for i, (value, label, color) in enumerate(stats):
        x, y = 486 + i % 2 * 176, 58 + i // 2 * 74
        body += [text(x, y, f"{value:,}", 36, color, 800), text(x, y + 20, label, 13, MUTED)]
    body.append(text(28, 356, "Less", 12, MUTED))
    for i, color in enumerate(["#2a2150"] + HEAT):
        body.append(f'<rect x="{60 + i * 17}" y="346" width="13" height="13" rx="3" fill="{color}"/>')
    body.append(text(168, 356, "More", 12, MUTED))
    return svg(W, 380, "Contributions: " + "; ".join(f"{v} {l}" for v, l, _ in stats), body,
               glow("g1", VIOLET, .28) + glow("g2", PINK, .2), css)


def bars(values, labels, x0, width, base, top, fill, every=1):
    peak, step, out = max(values) or 1, width / len(values), []
    marked = False
    for i, n in enumerate(values):
        w = min(24, step - 3)
        x = x0 + i * step + (step - w) / 2
        if n:
            h = max(3, (base - top) * n / peak)
            r = min(4, w / 2, h)
            out.append(f'<path class="g" style="animation-delay:{i * .03:.2f}s" d="M{x:.1f} {base}v{r - h:.1f}q0 {-r:.1f} {r:.1f} {-r:.1f}'
                       f'h{w - 2 * r:.1f}q{r:.1f} 0 {r:.1f} {r:.1f}v{h - r:.1f}z" fill="url(#{fill})"/>')
        if n == peak and not marked:
            out.append(text(x + w / 2, base - (base - top) - 7, n, 12, weight=700, anchor="middle"))
            marked = True
        if i % every == 0:
            out.append(text(x + w / 2, base + 19, labels[i], 11.5, MUTED, anchor="middle"))
    out.append(f'<path d="M{x0} {base + .5}h{width}" stroke="{GRID}"/>')
    return out


def habits(times):
    hours, week = [0] * 24, [0] * 7
    for t in times:
        hours[t.hour] += 1
        week[t.weekday()] += 1
    # userSpaceOnUse: the colour follows the height on the axis, not each bar's own size.
    defs = "".join(f'<linearGradient id="{n}" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="190" y2="84">'
                   f'<stop stop-color="{lo}"/><stop offset="1" stop-color="{hi}"/></linearGradient>'
                   for n, lo, hi in (("h", VIOLET, CYAN), ("d", PINK, ORANGE)))
    css = "@keyframes g{from{transform:scaleY(0)}}.g{transform-box:fill-box;transform-origin:bottom;animation:g .7s ease-out backwards}"
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    body = ['<circle cx="60" cy="240" r="240" fill="url(#g1)"/><circle cx="800" cy="0" r="240" fill="url(#g2)"/>',
            text(28, 42, "When I code", 19, weight=700),
            text(W - 28, 42, f"{len(times)} public commits in a year, Kyiv time", 13, MUTED, anchor="end")]
    body += bars(hours, [f"{h}:00" for h in range(24)], 28, 500, 190, 84, "h", 4)
    body += bars(week, names, 572, 240, 190, 84, "d")
    desc = "Public commits by hour and weekday"
    if times:
        desc += f"; busiest hour {hours.index(max(hours))}:00, busiest day {names[week.index(max(week))]}"
    return svg(W, 226, desc, body, defs + glow("g1", CYAN, .16) + glow("g2", ORANGE, .16), css)


def languages(user):
    sizes = {}
    for repo in user["repositories"]["nodes"]:
        if repo["name"] not in SKIP_REPOS:
            for edge in repo["languages"]["edges"]:
                name = edge["node"]["name"] if edge["node"]["name"] in LANGS else "Other"
                sizes[name] = sizes.get(name, 0) + edge["size"]
    total = sum(sizes.values())
    if not total:
        raise SystemExit("No language data returned; keeping the previous cards")
    rows = sorted(sizes.items(), key=lambda kv: (kv[0] == "Other", -kv[1]))
    cx, cy, r = 150, 134, 72
    circ = 2 * math.pi * r
    css = "@keyframes o{from{stroke-dashoffset:var(--c)}}@keyframes x{from{transform:scaleX(0)}}.x{transform-box:fill-box;transform-origin:left;animation:x .8s ease-out backwards}"
    body = ['<circle cx="150" cy="134" r="200" fill="url(#g1)"/><circle cx="760" cy="230" r="230" fill="url(#g2)"/>',
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{GRID}" stroke-width="26"/>']
    start = 0
    for name, size in rows:
        part = circ * size / total
        body.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{LANGS.get(name, OTHER)}" stroke-width="26" '
                    f'stroke-dasharray="{max(part - 2, .6):.2f} {circ:.2f}" transform="rotate({360 * start / circ - 90:.2f} {cx} {cy})"/>')
        start += part
    body += [text(cx, cy + 5, user["repositories"]["totalCount"], 34, weight=800, anchor="middle"),
             text(cx, cy + 24, "own repos", 12, MUTED, anchor="middle"),
             text(300, 42, "Languages", 19, weight=700),
             text(W - 28, 42, "by code size, public repositories", 13, MUTED, anchor="end")]
    for i, (name, size) in enumerate(rows):
        y, share = 74 + i * 29, size / total
        body += [text(300, y + 10, name, 14, weight=600),
                 f'<rect x="400" y="{y}" width="350" height="12" rx="4" fill="{GRID}" opacity=".6"/>',
                 f'<rect class="x" style="animation-delay:{i * .1:.1f}s" x="400" y="{y}" width="{max(3, 350 * share):.1f}" height="12" rx="4" fill="{LANGS.get(name, OTHER)}"/>',
                 text(W - 28, y + 11, f"{100 * share:.0f}%" if share >= .01 else "<1%", 14, weight=700, anchor="end")]
    return svg(W, 266, "Languages: " + ", ".join(f"{n} {100 * s / total:.1f}%" for n, s in rows), body,
               glow("g1", VIOLET, .25) + glow("g2", PINK, .18), css)


def project(name, lines, stack, colors):
    css = "@keyframes a{to{transform:translate(-50px,24px)}}.a{animation:a 7s ease-in-out infinite alternate}"
    body = ['<circle class="a" cx="390" cy="10" r="190" fill="url(#g1)"/><circle cx="20" cy="150" r="170" fill="url(#g2)"/>',
            '<rect x="24" y="24" width="34" height="5" rx="2.5" fill="url(#edge)"/>',
            text(24, 60, name, 22, weight=800)]
    body += [text(24, 86 + i * 20, line, 14.5, "#d9d2f0") for i, line in enumerate(lines)]
    body.append(text(388, 60, stack, 13, INK, 600, "end"))
    return svg(412, 128, f"{name}: {' '.join(lines)}. {stack}", body, glow("g1", colors[0], .55) + glow("g2", colors[1], .4),
               css, colors)


def main():
    user = api(PROFILE, login=LOGIN)["user"]
    days = [d for w in user["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    # Build everything first: a failure leaves the published artwork untouched.
    files = {"header": header(), "calendar": calendar(user, days), "habits": habits(commit_times(user)),
             "languages": languages(user)}
    files.update({"project-" + p[0].lower(): project(*p) for p in PROJECTS})
    OUT.mkdir(exist_ok=True)
    for name, content in files.items():
        (OUT / f"{name}.svg").write_text(content, encoding="utf-8", newline="\n")
    print("Built", len(files), "cards")


if __name__ == "__main__":
    main()
