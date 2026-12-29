"""Draws the profile dashboard (assets/*.svg) from public GitHub data.

Run: GH_TOKEN=... python3 scripts/build.py      (standard library only)
"""
import collections, datetime as dt, json, os, pathlib, urllib.request
from html import escape

USER = "Polinkhan"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets"
W = 840
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
THEMES = {
    "dark": dict(bg="#05060f", panel="#0b0d1c", line="#23263a", text="#f2f3f8", dim="#a0a6bc",
                 a="#b29dfb", b="#22d3ee", ok="#4ade80", langs=["#b29dfb", "#22d3ee", "#fbbf24", "#4ade80", "#f472b6", "#5b617a"]),
    "light": dict(bg="#ffffff", panel="#f6f6fb", line="#dcdeea", text="#0b0d1c", dim="#565c73",
                  a="#6d4fe0", b="#0b7f96", ok="#15803d", langs=["#6d4fe0", "#0e9ab5", "#d08700", "#15803d", "#c02672", "#9aa0b5"]),
}
QUERY = """query($u:String!){user(login:$u){
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}
 repositories(first:100,ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC){totalCount
  nodes{languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": f"bearer {os.environ['GH_TOKEN']}", "User-Agent": "profile-dashboard"})
    body = json.load(urllib.request.urlopen(req, timeout=30))
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]["user"]


def summarise(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    days = [(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    run = best = 0
    for _, n in days:
        run = run + 1 if n else 0
        best = max(best, run)
    weekday = [0] * 7
    for d, n in days:
        weekday[d.weekday()] += n
    # Only complete weeks, so the line never ends in a misleading dip.
    weeks = [(dt.date.fromisoformat(w["contributionDays"][0]["date"]), sum(d["contributionCount"] for d in w["contributionDays"]))
             for w in cal["weeks"] if len(w["contributionDays"]) == 7]
    size = collections.Counter()
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            size[e["node"]["name"]] += e["size"]
    total = sum(size.values()) or 1
    langs = [(k, 100 * v / total) for k, v in size.most_common(5)]
    langs.append(("Other", max(0.0, 100 - sum(p for _, p in langs))))
    return dict(total=cal["totalContributions"], active=sum(n > 0 for _, n in days), streak=best,
                busiest=max(days, key=lambda x: x[1]), weekday=weekday, weeks=weeks, langs=langs,
                repos=user["repositories"]["totalCount"], today=days[-1][0])


def text(x, y, s, size, fill, font=SANS, weight=400, anchor="start", cls=""):
    c = f' class="{cls}"' if cls else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{c}>{escape(str(s))}</text>')


def svg(h, title, desc, body, t, css=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-labelledby="t d">'
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc><style>{css}'
            '@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style>'
            f'<rect x=".5" y=".5" width="{W-1}" height="{h-1}" rx="14" fill="{t["bg"]}" stroke="{t["line"]}"/>{body}</svg>\n')


def hero(s, t):
    o = [f'<path d="M.5 48V14.5a14 14 0 0 1 14-14H825.5a14 14 0 0 1 14 14V48Z" fill="{t["panel"]}" stroke="{t["line"]}"/>',
         text(28, 30, "polin@dhaka", 15, t["a"], MONO, 600), text(136, 30, "~ $ noc --watch self", 15, t["dim"], MONO),
         f'<rect class="cur" x="326" y="17" width="9" height="17" fill="{t["b"]}"/>',
         f'<circle class="pulse" cx="697" cy="25" r="5" fill="{t["ok"]}"/>', text(812, 30, "operational", 15, t["ok"], MONO, 500, "end"),
         text(28, 106, "Polin Khan", 46, t["text"], SANS, 700),
         text(28, 138, "I build the systems that watch other systems: NOC, security and AI platforms.", 18, t["dim"])]
    # signal: contributions per week
    x0, x1, y0, y1 = 28, 812, 200, 318
    weeks = s["weeks"]
    top = max(n for _, n in weeks) or 1
    px = lambda i: x0 + (x1 - x0) * i / (len(weeks) - 1)
    py = lambda n: y1 - (y1 - y0) * n / top
    o.append(text(x0, 182, "Contributions per week, last 12 months", 15, t["dim"], MONO))
    for f in (0, .5, 1):
        y = y1 - (y1 - y0) * f
        o.append(f'<path d="M{x0} {y:.1f}H{x1}" stroke="{t["line"]}" stroke-dasharray="{"0" if f == 0 else "2 6"}"/>')
    pts = [(px(i), py(n)) for i, (_, n) in enumerate(weeks)]
    d = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    o.append(f'<defs><linearGradient id="f" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{t["a"]}" stop-opacity=".34"/><stop offset="1" stop-color="{t["a"]}" stop-opacity="0"/></linearGradient>'
             f'<linearGradient id="s" gradientUnits="userSpaceOnUse" x1="{x0}" y1="0" x2="{x1}" y2="0"><stop stop-color="{t["a"]}"/><stop offset="1" stop-color="{t["b"]}"/></linearGradient></defs>')
    o.append(f'<path class="area" d="{d}L{x1} {y1}L{x0} {y1}Z" fill="url(#f)"/>')
    o.append(f'<path class="sig" pathLength="1" d="{d}" fill="none" stroke="url(#s)" stroke-width="2.5" stroke-linejoin="round"/>')
    pi = max(range(len(weeks)), key=lambda i: weeks[i][1])
    ex, ey = pts[pi]
    side = "end" if ex > W / 2 else "start"
    o.append(f'<g class="peak"><circle cx="{ex:.1f}" cy="{ey:.1f}" r="5" fill="{t["bg"]}" stroke="{t["b"]}" stroke-width="2.5"/>'
             + text(ex + (-14 if side == "end" else 14), ey + 5, f"peak week: {top}", 14, t["text"], MONO, 600, side) + "</g>")
    last = None
    for i, (day, _) in enumerate(weeks):
        if day.month != last and day.day <= 7 and day.month % 2 == 1 and 1 < i < len(weeks) - 2:
            o.append(text(px(i), 340, day.strftime("%b"), 14, t["dim"], MONO, 400, "middle"))
        last = day.month
    # readouts
    bd, bn = s["busiest"]
    tiles = [(f'{s["total"]:,}', "contributions"), (s["active"], "active days"), (f'{s["streak"]} days', "longest streak"),
             (bn, f'on {bd.day} {bd.strftime("%b")}, busiest day')]
    for i, (v, label) in enumerate(tiles):
        x = 28 + i * 196
        if i:
            o.append(f'<path d="M{x-14} 372V424" stroke="{t["line"]}"/>')
        o.append(text(x, 398, v, 30, t["text"], SANS, 700))
        o.append(text(x, 422, label, 15, t["dim"]))
    css = ("@keyframes draw{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}@keyframes in{from{opacity:0}to{opacity:1}}"
           "@keyframes blink{50%{opacity:0}}@keyframes pulse{50%{opacity:.35}}"
           ".sig{stroke-dasharray:1;animation:draw 2.4s ease-out both}.area{animation:in 1.2s 1.6s ease-out both}.peak{animation:in .5s 2.2s ease-out both}"
           ".cur{animation:blink 1.1s steps(1) infinite}.pulse{animation:pulse 2.4s ease-in-out infinite}")
    desc = f'{s["total"]} contributions in the last year on {s["active"]} active days. Longest streak {s["streak"]} days.'
    return svg(448, "Polin Khan: GitHub activity dashboard", desc, "".join(o), t, css)


def detail(s, t):
    o = [text(28, 38, f'Languages across {s["repos"]} public repos', 15, t["dim"], MONO), '<clipPath id="c"><rect x="28" y="56" width="440" height="16" rx="8"/></clipPath><g clip-path="url(#c)">']
    x = 28.0
    for (name, p), c in zip(s["langs"], t["langs"]):
        w = 440 * p / 100
        o.append(f'<rect x="{x:.1f}" y="56" width="{max(w - 2, 1):.1f}" height="16" fill="{c}"/>')
        x += w
    o.append("</g>")
    for i, ((name, p), c) in enumerate(zip(s["langs"], t["langs"])):
        cx, cy = 28 + (i % 2) * 230, 108 + (i // 2) * 32
        o.append(f'<circle cx="{cx+6}" cy="{cy-5}" r="6" fill="{c}"/>')
        o.append(text(cx + 22, cy, name, 16, t["text"], SANS, 500))
        o.append(text(cx + 200, cy, f"{p:.1f}%", 15, t["dim"], MONO, 400, "end"))
    o.append(f'<path d="M504 24V186" stroke="{t["line"]}"/>')
    o.append(text(532, 38, "Contributions by weekday", 15, t["dim"], MONO))
    top = max(s["weekday"]) or 1
    for i, (n, d) in enumerate(zip(s["weekday"], ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))):
        bx, h = 532 + i * 40.7, max(2, 72 * n / top)
        o.append(f'<rect x="{bx:.1f}" y="{154-h:.1f}" width="30" height="{h:.1f}" rx="4" fill="{t["b"] if n == top else t["a"]}" fill-opacity="{1 if n == top else .55}"/>')
        o.append(text(bx + 15, 146 - h, n, 13, t["text"], MONO, 500, "middle"))
        o.append(text(bx + 15, 176, d, 13, t["dim"], MONO, 400, "middle"))
    desc = ", ".join(f"{k} {p:.1f}%" for k, p in s["langs"])
    return svg(206, "Languages and weekly rhythm", desc, "".join(o), t)


if __name__ == "__main__":
    stats = summarise(fetch())
    OUT.mkdir(exist_ok=True)
    for name, theme in THEMES.items():
        (OUT / f"activity-{name}.svg").write_text(hero(stats, theme), encoding="utf-8")
        (OUT / f"detail-{name}.svg").write_text(detail(stats, theme), encoding="utf-8")
    print({k: v for k, v in stats.items() if k != "weeks"})
