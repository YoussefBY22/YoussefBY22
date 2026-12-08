#!/usr/bin/env python3
"""Génère les cartes SVG du profil (statistiques, langages, série, projets).

Aucun service externe : tout vient de l'API GitHub et les images sont
enregistrées dans assets/. Utilisation : GITHUB_TOKEN=... python scripts/generate.py
"""
import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from html import escape

USER = "YoussefBY22"
PINNED = [
    "Cadrage-GenerationDoc-IA",
    "GymFlow-Application-Salle-de-Sport",
    "Cursus-Plateforme-Elearning",
    "Free-AI-Video-Studio",
    "Gestion-Tresorerie-Associations",
]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")

BG, BORDER, TEXT, MUTED, ACCENT = "#0d1117", "#30363d", "#e6edf3", "#8b949e", "#36bcf7"
FONT = "-apple-system,Segoe UI,Helvetica,Arial,sans-serif"
LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Dart": "#00B4AB",
    "HTML": "#e34c26", "CSS": "#563d7c", "C++": "#f34b7d", "C": "#555555", "Java": "#b07219",
    "Kotlin": "#A97BFF", "Swift": "#F05138", "Shell": "#89e051", "PowerShell": "#012456",
    "Jupyter Notebook": "#DA5B0B", "PLpgSQL": "#336790", "Dockerfile": "#384d54",
    "CMake": "#DA3434", "Ruby": "#701516", "Go": "#00ADD8", "SCSS": "#c6538c",
}


def token():
    t = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if t:
        return t
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


TOKEN = token()


def call(url, data=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode() if data else None,
        headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json",
                 "User-Agent": "profile-card-generator"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def graphql(query, variables=None):
    res = call("https://api.github.com/graphql", {"query": query, "variables": variables or {}})
    if "errors" in res:
        raise RuntimeError(res["errors"])
    return res["data"]


def svg(width, height, body, title):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>'
        f'<g font-family="{FONT}">{body}</g></svg>'
    )


def write(name, content):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("écrit", name)


def fmt_range(a, b):
    return f"{a.strftime('%d %b %Y')} – {b.strftime('%d %b %Y')}"


# ---------- données ----------
def contributions():
    info = graphql("query($l:String!){user(login:$l){createdAt}}", {"l": USER})["user"]
    start = datetime.fromisoformat(info["createdAt"].replace("Z", "+00:00"))
    now = datetime.now(timezone.utc)
    days, totals = {}, {"commits": 0, "prs": 0, "issues": 0, "reviews": 0, "total": 0}
    year = start.year
    while year <= now.year:
        frm = max(start, datetime(year, 1, 1, tzinfo=timezone.utc))
        to = min(now, datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc))
        d = graphql(
            """query($l:String!,$f:DateTime!,$t:DateTime!){user(login:$l){contributionsCollection(from:$f,to:$t){
            totalCommitContributions totalPullRequestContributions totalIssueContributions
            totalPullRequestReviewContributions
            contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}""",
            {"l": USER, "f": frm.isoformat(), "t": to.isoformat()},
        )["user"]["contributionsCollection"]
        totals["commits"] += d["totalCommitContributions"]
        totals["prs"] += d["totalPullRequestContributions"]
        totals["issues"] += d["totalIssueContributions"]
        totals["reviews"] += d["totalPullRequestReviewContributions"]
        for w in d["contributionCalendar"]["weeks"]:
            for x in w["contributionDays"]:
                days[x["date"]] = x["contributionCount"]
        year += 1
    totals["total"] = sum(days.values())
    return days, totals, start.date()


def streaks(days):
    ordered = sorted(days)
    longest, cur_len, cur_start, best = 0, 0, None, (None, None)
    run = []
    for d in ordered:
        if days[d] > 0:
            if not run:
                cur_start = d
            run.append(d)
            if len(run) > longest:
                longest, best = len(run), (cur_start, d)
        else:
            run = []
    today = date.today()
    cur, cur_range = 0, (None, None)
    d = today
    if days.get(d.isoformat(), 0) == 0:  # aujourd'hui pas encore compté
        d -= timedelta(days=1)
    end = d
    while days.get(d.isoformat(), 0) > 0:
        cur += 1
        d -= timedelta(days=1)
    if cur:
        cur_range = (d + timedelta(days=1), end)
    return cur, cur_range, longest, best


def repos():
    out, page = [], 1
    while True:
        r = call(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner")
        out += r
        if len(r) < 100:
            return out
        page += 1


# ---------- cartes ----------
def card_stats(totals, since, public):
    stars = sum(r["stargazers_count"] for r in public)
    items = [
        ("Contributions", totals["total"]), ("Commits", totals["commits"]),
        ("Pull requests", totals["prs"]), ("Dépôts publics", len(public)),
    ]
    body = (f'<text x="25" y="38" font-size="17" font-weight="600" fill="{ACCENT}">Activité GitHub</text>'
            f'<text x="470" y="38" font-size="11" fill="{MUTED}" text-anchor="end">depuis {since.year}</text>')
    for i, (label, val) in enumerate(items):
        x, y = 25 + (i % 2) * 225, 78 + (i // 2) * 50
        body += (f'<text x="{x}" y="{y}" font-size="26" font-weight="700" fill="{TEXT}">{val}</text>'
                 f'<text x="{x}" y="{y + 18}" font-size="12" fill="{MUTED}">{label}</text>')
    return svg(495, 190, body, "Statistiques GitHub")


def card_streak(cur, cur_range, longest, best, total):
    def col(cx, big, label, sub, color=TEXT):
        return (f'<text x="{cx}" y="82" font-size="34" font-weight="700" fill="{color}" text-anchor="middle">{big}</text>'
                f'<text x="{cx}" y="108" font-size="13" fill="{color if color != TEXT else MUTED}" text-anchor="middle">{label}</text>'
                f'<text x="{cx}" y="128" font-size="11" fill="{MUTED}" text-anchor="middle">{sub}</text>')

    cr = fmt_range(*cur_range) if cur else "—"
    br = fmt_range(date.fromisoformat(best[0]), date.fromisoformat(best[1])) if best[0] else "—"
    body = (f'<text x="25" y="38" font-size="17" font-weight="600" fill="{ACCENT}">Régularité</text>'
            + col(90, total, "Contributions", "au total")
            + col(247, cur, "Série en cours", cr, ACCENT)
            + col(405, longest, "Record", br)
            + f'<line x1="168" y1="62" x2="168" y2="132" stroke="{BORDER}"/>'
            + f'<line x1="326" y1="62" x2="326" y2="132" stroke="{BORDER}"/>')
    return svg(495, 160, body, "Série de contributions")


def card_langs(public):
    totals = {}
    for r in public:
        if r["fork"]:
            continue
        for lang, n in call(r["languages_url"]).items():
            totals[lang] = totals.get(lang, 0) + n
    total = sum(totals.values()) or 1
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:7]
    body = f'<text x="25" y="38" font-size="17" font-weight="600" fill="{ACCENT}">Langages les plus utilisés</text>'
    # barre empilée
    x = 25.0
    body += '<clipPath id="bar"><rect x="25" y="54" width="445" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">'
    for lang, n in top:
        w = 445 * n / total
        body += f'<rect x="{x:.1f}" y="54" width="{w:.1f}" height="10" fill="{LANG_COLORS.get(lang, "#8b949e")}"/>'
        x += w
    body += f'<rect x="{x:.1f}" y="54" width="{max(0, 470 - x):.1f}" height="10" fill="{BORDER}"/></g>'
    for i, (lang, n) in enumerate(top):
        cx, cy = 25 + (i % 2) * 225, 92 + (i // 2) * 24
        body += (f'<circle cx="{cx + 5}" cy="{cy - 4}" r="5" fill="{LANG_COLORS.get(lang, "#8b949e")}"/>'
                 f'<text x="{cx + 18}" y="{cy}" font-size="12.5" fill="{TEXT}">{escape(lang)}</text>'
                 f'<text x="{cx + 200}" y="{cy}" font-size="12" fill="{MUTED}" text-anchor="end">{100 * n / total:.1f} %</text>')
    return svg(495, 190, body, "Langages les plus utilisés")


def card_calendar(days, total_year):
    today = date.today()
    start = today - timedelta(days=today.weekday() + 1 if today.weekday() != 6 else 0) - timedelta(weeks=51)
    vals = [days.get((start + timedelta(days=i)).isoformat(), 0) for i in range(52 * 7)]
    mx = max(vals) or 1
    palette = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]

    def level(v):
        return 0 if v == 0 else min(4, 1 + int(3 * (v - 1) / max(mx - 1, 1) + 0.0001))

    body = (f'<text x="25" y="30" font-size="17" font-weight="600" fill="{ACCENT}">Contributions sur un an</text>'
            f'<text x="470" y="30" font-size="11" fill="{MUTED}" text-anchor="end">{total_year} contributions</text>')
    cell, gap, x0, y0 = 8, 1, 13, 46
    for w in range(52):
        for d in range(7):
            day = start + timedelta(days=w * 7 + d)
            if day > today:
                continue
            v = days.get(day.isoformat(), 0)
            body += (f'<rect x="{x0 + w * (cell + gap)}" y="{y0 + d * (cell + gap)}" width="{cell}" height="{cell}" '
                     f'rx="1.5" fill="{palette[level(v)]}"/>')
    lx = 470 - 5 * 11 - 60
    body += f'<text x="{lx - 6}" y="{y0 + 7 * 9 + 24}" font-size="10" fill="{MUTED}" text-anchor="end">Moins</text>'
    for i, c in enumerate(palette):
        body += f'<rect x="{lx + i * 11}" y="{y0 + 7 * 9 + 16}" width="8" height="8" rx="1.5" fill="{c}"/>'
    body += f'<text x="{lx + 5 * 11 + 2}" y="{y0 + 7 * 9 + 24}" font-size="10" fill="{MUTED}">Plus</text>'
    return svg(495, 160, body, "Calendrier des contributions")


def wrap(text, width, lines):
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 > width:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1].rstrip(" ,.;") + "…"
    return out


def card_pin(r):
    name = r["name"]
    desc = r.get("description") or ""
    body = (f'<text x="25" y="36" font-size="15" font-weight="600" fill="{ACCENT}">{escape(name)}</text>')
    for i, line in enumerate(wrap(desc, 76, 3)):
        body += f'<text x="25" y="{62 + i * 18}" font-size="12" fill="{MUTED}">{escape(line)}</text>'
    lang = r.get("language")
    y = 138
    if lang:
        body += (f'<circle cx="31" cy="{y - 4}" r="5" fill="{LANG_COLORS.get(lang, "#8b949e")}"/>'
                 f'<text x="43" y="{y}" font-size="12" fill="{TEXT}">{escape(lang)}</text>')
    if r["stargazers_count"]:
        body += (f'<text x="470" y="{y}" font-size="12" fill="{MUTED}" text-anchor="end">'
                 f'★ {r["stargazers_count"]}</text>')
    return svg(495, 160, body, name)


def main():
    days, totals, since = contributions()
    cur, cur_range, longest, best = streaks(days)
    public = [r for r in repos() if not r["private"]]
    write("stats.svg", card_stats(totals, since, public))
    write("streak.svg", card_streak(cur, cur_range, longest, best, totals["total"]))
    year_ago = (date.today() - timedelta(days=365)).isoformat()
    write("calendar.svg", card_calendar(days, sum(v for k, v in days.items() if k > year_ago)))
    write("langs.svg", card_langs(public))
    by_name = {r["name"]: r for r in public}
    for n in PINNED:
        if n in by_name:
            write(f"pin-{n}.svg", card_pin(by_name[n]))
        else:
            print("introuvable :", n, file=sys.stderr)


if __name__ == "__main__":
    main()
