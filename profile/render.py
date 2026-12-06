#!/usr/bin/env python3
"""Profile card renderer: writes every animated SVG card into profile/cards/.

Run:  python profile/render.py            (animated)
      STATIC=1 python profile/render.py   (final frame only, no animation)
Env:  GITHUB_TOKEN  -> live data from the GitHub GraphQL API (otherwise labelled sample data)
Needs: pip install fonttools pillow
"""
import os, re, io, json, math, base64, random, urllib.request, urllib.error
import datetime as dt
from html import escape
from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools import subset
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "cards"
STATIC = os.environ.get("STATIC") == "1"

# ───────────────────────────── YOUR DETAILS (edit me) ─────────────────────────────
# Everything here except USERNAME is SAMPLE text: replace it with your own details.
CFG = dict(
    username="NaveenAjayB",
    name="Naveen Ajay B",                                   # SAMPLE
    roles=["Full-Stack Developer", "AI / ML Enthusiast",    # SAMPLE
           "Competitive Programmer", "Problem Solver"],
    location="Chennai, India",                              # SAMPLE
    college="SRM Institute of Science and Technology · 2023 – 2027",  # SAMPLE
    learning="Learning system design & cloud-native apps",  # SAMPLE
    top_skills="React, Node.js, Python, TypeScript, MongoDB",  # SAMPLE
    status="open to internships",                           # SAMPLE
    # name, one-line description, language, tech slugs (see icons.json), solid colour key
    projects=[
        ("university-admission-query-chatbot-SRM-", "AI chatbot that answers university admission queries instantly, 24x7.", "TypeScript", ["typescript", "nodedotjs", "mongodb"], "tangerine"),
        ("Internlink", "Platform connecting students with internship openings and mentors.", "JavaScript", ["react", "nodedotjs", "mongodb"], "blush"),
        ("editorshub-telebot", "Telegram bot that streamlines requests between editors and clients.", "Python", ["python", "telegram", "docker"], "sage"),
        ("project-four", "SAMPLE: replace with your fourth project's one-line description.", "Python", ["python", "fastapi", "postgresql"], "butter"),
    ],
    # label, slug, solved/rating text, big number, progress 0..1, profile url
    platforms=[
        ("LeetCode", "leetcode", "problems solved", 250, 0.50, "https://leetcode.com/u/NaveenAjayB"),
        ("CodeChef", "codechef", "problems solved", 120, 0.40, "https://www.codechef.com/users/NaveenAjayB"),
        ("GeeksforGeeks", "geeksforgeeks", "problems solved", 300, 0.60, "https://www.geeksforgeeks.org/user/NaveenAjayB"),
        ("HackerRank", "hackerrank", "badges earned", 30, 0.45, "https://www.hackerrank.com/profile/NaveenAjayB"),
    ],
    links=[  # label, slug, url
        ("Email", "gmail", "mailto:you@example.com"),                 # SAMPLE
        ("LinkedIn", "linkedin", "https://www.linkedin.com/in/NaveenAjayB"),  # SAMPLE
        ("LeetCode", "leetcode", "https://leetcode.com/u/NaveenAjayB"),
        ("CodeChef", "codechef", "https://www.codechef.com/users/NaveenAjayB"),
        ("GeeksforGeeks", "geeksforgeeks", "https://www.geeksforgeeks.org/user/NaveenAjayB"),
        ("HackerRank", "hackerrank", "https://www.hackerrank.com/profile/NaveenAjayB"),
        ("GitHub", "github", "https://github.com/NaveenAjayB"),
    ],
    # Tech stack: 3 rings x 12 tools (slug, label)
    rings=[
        ("languages & web", "#FF8A3D", [("python", "Python"), ("javascript", "JavaScript"), ("typescript", "TypeScript"), ("cplusplus", "C++"), ("c", "C"), ("openjdk", "Java"), ("html5", "HTML5"), ("css", "CSS"), ("react", "React"), ("nextdotjs", "Next.js"), ("tailwindcss", "Tailwind"), ("bootstrap", "Bootstrap")]),
        ("backend & data", "#8FD694", [("nodedotjs", "Node.js"), ("express", "Express"), ("flask", "Flask"), ("fastapi", "FastAPI"), ("mongodb", "MongoDB"), ("mysql", "MySQL"), ("postgresql", "PostgreSQL"), ("firebase", "Firebase"), ("redis", "Redis"), ("supabase", "Supabase"), ("graphql", "GraphQL"), ("telegram", "Telegram")]),
        ("ai & tooling", "#FFD45C", [("tensorflow", "TensorFlow"), ("pytorch", "PyTorch"), ("scikitlearn", "scikit-learn"), ("numpy", "NumPy"), ("pandas", "pandas"), ("opencv", "OpenCV"), ("jupyter", "Jupyter"), ("git", "Git"), ("github", "GitHub"), ("docker", "Docker"), ("postman", "Postman"), ("vercel", "Vercel")]),
    ],
)
USER = CFG["username"]

# ───────────────────────────── palette ─────────────────────────────
BG, BORDER = "#0F1012", "#26292E"
TXT, MUTED = "#F3EEE6", "#A29C94"
TANG, BUTTER, SAGE, BLUSH = "#FF8A3D", "#FFD45C", "#8FD694", "#FF9EB1"
HEAT = ["#1C1E22", "#2E4429", "#4C7A38", "#8FD694", "#FFD45C", "#FF8A3D"]
SOLID = {"tangerine": TANG, "blush": BLUSH, "sage": SAGE, "butter": BUTTER}
INK = "#1A1410"  # dark text on solid cards
BRAND = {
    "python": "#3776AB", "javascript": "#F7DF1E", "typescript": "#3178C6", "cplusplus": "#00599C", "c": "#A8B9CC",
    "openjdk": "#ED8B00", "html5": "#E34F26", "css": "#1572B6", "react": "#2AA9C9", "nextdotjs": "#111111",
    "tailwindcss": "#06A3BF", "bootstrap": "#7952B3", "nodedotjs": "#5FA04E", "express": "#222222", "flask": "#222222",
    "fastapi": "#009688", "mongodb": "#47A248", "mysql": "#4479A1", "postgresql": "#4169E1", "firebase": "#FFA611",
    "redis": "#DC382D", "supabase": "#3ECF8E", "graphql": "#E10098", "telegram": "#26A5E4", "tensorflow": "#FF6F00",
    "pytorch": "#EE4C2C", "scikitlearn": "#F7931E", "numpy": "#4D77CF", "pandas": "#150458", "opencv": "#5C3EE8",
    "jupyter": "#F37626", "git": "#F05032", "github": "#181717", "docker": "#2496ED", "postman": "#FF6C37",
    "vercel": "#111111", "gmail": "#EA4335", "linkedin": "#0A66C2", "leetcode": "#FFA116", "codechef": "#5B4638",
    "geeksforgeeks": "#2F8D46", "hackerrank": "#00A650",
}
ICONS = json.loads((HERE / "icons.json").read_text())


def n(x):
    """compact number for SVG output"""
    s = f"{x:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def brand(slug):
    """brand colour, darkened when it is too light for a cream ball"""
    h = BRAND.get(slug, "#333333").lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    if lum > 0.55:
        f = 0.5 / lum
        r, g, b = (int(c * f) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def lerp_hex(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{int(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def kf(name, stops):
    """keyframes: stops = [(percent, 'css declarations')]"""
    return "@keyframes %s{%s}" % (name, "".join(f"{n(p)}%{{{c}}}" for p, c in stops))


# ───────────────────────────── fonts ─────────────────────────────
FONT_DIRS = [ROOT / "node_modules/@fontsource", HERE / "fonts"]


class Font:
    def __init__(self, path):
        self.path = Path(path)
        self.t = TTFont(str(path))
        self.upm = self.t["head"].unitsPerEm
        self.cmap = self.t.getBestCmap()
        self.hmtx = self.t["hmtx"]

    def adv(self, ch):
        g = self.cmap.get(ord(ch)) or self.cmap.get(ord(" "))
        return self.hmtx[g][0]

    def width(self, txt, size, ls=0.0):
        return sum(self.adv(c) for c in txt) * size / self.upm + ls * len(txt)

    def subset_b64(self, chars):
        o = subset.Options()
        o.flavor = "woff"
        o.hinting = False
        o.layout_features = ["kern"]
        o.name_IDs = []
        o.notdef_outline = False
        f = TTFont(str(self.path))
        s = subset.Subsetter(o)
        s.populate(text="".join(sorted(chars)))
        s.subset(f)
        f.flavor = "woff"
        buf = io.BytesIO()
        f.save(buf)
        return base64.b64encode(buf.getvalue()).decode()


def _find_font(pkg, weight, fallback):
    for d in FONT_DIRS:
        p = d / pkg / "files" / f"{pkg}-latin-{weight}-normal.woff"
        if p.exists():
            return Font(p)
    for fb in fallback:  # bundled TTFs, used when @fontsource is not installed
        p = HERE / "fonts" / fb
        if p.exists():
            return Font(p)
    raise SystemExit(f"font {pkg} {weight} not found")


_BR = ["BricolageGrotesque-Regular.ttf", "BricolageGrotesque-Bold.ttf"]
FONTS = {
    ("b", 500): _find_font("bricolage-grotesque", 500, _BR[:1]),
    ("b", 700): _find_font("bricolage-grotesque", 700, _BR[1:]),
    ("b", 800): _find_font("bricolage-grotesque", 800, _BR[1:]),
    ("m", 400): _find_font("fragment-mono", 400, ["DMMono-Regular.ttf"]),
}
FAMILY = {"b": "BG", "m": "FM"}


def W(txt, size, wt=700, fam="b", ls=0.0):
    return FONTS[(fam, wt)].width(txt, size, ls)


def wrap(txt, size, maxw, wt=500, fam="b"):
    words, lines, cur = txt.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if W(t, size, wt, fam) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


# ───────────────────────────── card ─────────────────────────────
class Card:
    def __init__(self, name, w, h, label="", sample=False, bg=True):
        self.name, self.w, self.h, self.label, self.sample, self.bg = name, w, h, label or name, sample, bg
        self.defs, self.css, self.body, self.chars, self._once, self._id = [], [], [], {}, set(), 0

    def id(self, p="i"):
        self._id += 1
        return f"{p}{self._id}"

    def add(self, s):
        self.body.append(s)

    def define(self, key, s):
        if key not in self._once:
            self._once.add(key)
            self.defs.append(s)

    def style(self, s):  # animation css: dropped in STATIC mode
        if not STATIC:
            self.css.append(s)

    def smil(self, s):  # SMIL: dropped in STATIC mode
        return "" if STATIC else s

    def T(self, x, y, txt, size, fill=TXT, wt=700, fam="m_", anchor="start", cls="", ls=0, extra=""):
        fam = "b" if fam == "m_" else fam
        self.chars.setdefault((fam, wt), set()).update(txt)
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        c = f' class="{cls}"' if cls else ""
        l = f' letter-spacing="{n(ls)}"' if ls else ""
        return (f'<text x="{n(x)}" y="{n(y)}" font-family="{FAMILY[fam]},sans-serif" font-weight="{wt}" '
                f'font-size="{n(size)}" fill="{fill}"{a}{c}{l}{extra}>{escape(txt, quote=False)}</text>')

    def M(self, x, y, txt, size, fill=MUTED, **kw):  # mono text shortcut
        return self.T(x, y, txt, size, fill, 400, "m", **kw)

    # glossy cream 3D ball carrying a brand logo, centred on 0,0
    def ball(self, r, slug, extra=""):
        self.define("gb", '<radialGradient id="gb" cx="38%" cy="32%" r="75%"><stop offset="0" stop-color="#FFFFFF"/>'
                    '<stop offset=".55" stop-color="#E4DCCD"/><stop offset="1" stop-color="#B7AD9E"/></radialGradient>'
                    '<radialGradient id="gbr" cx="50%" cy="50%" r="50%"><stop offset=".78" stop-color="#000" stop-opacity="0"/>'
                    '<stop offset="1" stop-color="#5A5040" stop-opacity=".55"/></radialGradient>'
                    '<filter id="gbs" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="2.2"/></filter>')
        s = r * 1.12 / 24
        logo = f'<path transform="scale({n(s)}) translate(-12 -12)" d="{ICONS[slug]}" fill="{brand(slug)}"/>' if slug else ""
        return (f'<ellipse cx="{n(r * .12)}" cy="{n(r * 1.02)}" rx="{n(r * .85)}" ry="{n(r * .22)}" fill="#000" opacity=".45" filter="url(#gbs)"/>'
                f'<circle r="{n(r)}" fill="url(#gb)"/><circle r="{n(r)}" fill="url(#gbr)"/>{logo}'
                f'<ellipse cx="{n(-r * .3)}" cy="{n(-r * .42)}" rx="{n(r * .36)}" ry="{n(r * .2)}" fill="#fff" opacity=".85" transform="rotate(-30 {n(-r * .3)} {n(-r * .42)})"/>{extra}')

    def icon(self, slug, x, y, size, fill):
        return f'<path transform="translate({n(x)} {n(y)}) scale({n(size / 24)})" d="{ICONS[slug]}" fill="{fill}"/>'

    def render(self):
        tag = self.M(self.w - 22, 26, "sample data", 11, "#6B665F", anchor="end") if self.sample else ""
        faces = ""
        for (fam, wt), chars in sorted(self.chars.items()):
            b64 = FONTS[(fam, wt)].subset_b64(chars | {" "})
            faces += (f"@font-face{{font-family:{FAMILY[fam]};font-weight:{wt};"
                      f"src:url(data:font/woff;base64,{b64}) format('woff')}}")
        css = faces + "".join(self.css)
        if not STATIC:
            css += "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
        box = (f'<rect x=".5" y=".5" width="{self.w - 1}" height="{self.h - 1}" rx="18" fill="{BG}" stroke="{BORDER}"/>'
               if self.bg else "")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.label)}">'
               f"<title>{escape(self.label, quote=False)}</title><style>{css}</style><defs>{''.join(self.defs)}</defs>"
               f"{box}{''.join(self.body)}{tag}</svg>")
        return re.sub(r"&(?!(?:amp|lt|gt|quot|apos|#\d+|#x[0-9a-fA-F]+);)", "&amp;", svg)


CARDS = []


def card(fn):
    CARDS.append(fn)
    return fn

# ───────────────────────────── data ─────────────────────────────
TODAY = dt.date.today()
Q = """query($login:String!){user(login:$login){name createdAt followers{totalCount}
 repositories(ownerAffiliations:OWNER,isFork:false,first:100){totalCount nodes{stargazerCount
  languages(first:8,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 pullRequests{totalCount} issues{totalCount}
 repositoriesContributedTo(first:1,contributionTypes:[COMMIT,PULL_REQUEST,ISSUE,REPOSITORY]){totalCount}
 contributionsCollection{totalCommitContributions contributionCalendar{totalContributions
  weeks{contributionDays{date contributionCount weekday}}}}}}"""


def http(url, data=None, headers=None, timeout=20):
    req = urllib.request.Request(url, data=data, headers=headers or {"User-Agent": "profile-cards"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def levels(weeks):
    nz = sorted(c for w in weeks for _, c in w if c > 0)
    if not nz:
        return lambda c: 0
    cuts = [nz[min(len(nz) - 1, int(len(nz) * q))] for q in (0.2, 0.4, 0.6, 0.8)]
    return lambda c: 0 if c == 0 else 1 + sum(c > x for x in cuts)


def sample_calendar():
    rnd = random.Random(7)
    start = TODAY - dt.timedelta(days=364)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to Sunday
    weeks, d, wk = [], start, []
    while d <= TODAY:
        base = 0.55 + 0.35 * math.sin(d.toordinal() / 23.0)
        busy = rnd.random() < base * (0.35 if d.weekday() >= 5 else 0.8)
        c = int(rnd.expovariate(1 / 4.0)) + 1 if busy else 0
        if rnd.random() < 0.02:
            c += rnd.randint(8, 16)
        wk.append((d, c))
        if len(wk) == 7:
            weeks.append(wk)
            wk = []
        d += dt.timedelta(days=1)
    if wk:
        weeks.append(wk)
    return weeks


def placeholder_avatar():
    S = 300
    im = Image.new("RGB", (S, S), "#2A2D33")
    px = im.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2 * S)
            px[x, y] = tuple(int(a + (b - a) * t) for a, b in zip((255, 138, 61), (255, 212, 92)))
    d = ImageDraw.Draw(im)
    d.ellipse((95, 55, 205, 165), fill="#1A1410")
    d.ellipse((40, 175, 260, 400), fill="#1A1410")
    return im


def fetch_scrape_achievements():
    html = http(f"https://github.com/{USER}?tab=achievements", timeout=15).decode("utf8", "ignore")
    out = []
    for blk in html.split("achievement-badge-card")[1:]:
        m = re.search(r"<h3[^>]*>\s*([^<]+?)\s*</h3>", blk)
        if not m:
            continue
        t = re.search(r"achievement-tier-label[^>]*>\s*x(\d+)", blk)
        out.append((m.group(1).strip(), int(t.group(1)) if t else 1))
    return out


def load():
    D = dict(sample=True, name=CFG["name"], followers=41, repos=12, stars=23, commits=842, prs=37, issues=14,
             contributed=9, created=dt.date(2023, 6, 14), langs=[], achievements=[], avatar=None, total=0)
    token = os.environ.get("GITHUB_TOKEN")
    weeks = None
    if token:
        try:
            body = json.dumps({"query": Q, "variables": {"login": USER}}).encode()
            r = json.loads(http("https://api.github.com/graphql", body,
                                {"Authorization": f"bearer {token}", "User-Agent": "profile-cards"}))
            u = r["data"]["user"]
            cc = u["contributionsCollection"]
            weeks = [[(dt.date.fromisoformat(d["date"]), d["contributionCount"]) for d in w["contributionDays"]]
                     for w in cc["contributionCalendar"]["weeks"]]
            lang = {}
            stars = 0
            for rp in u["repositories"]["nodes"]:
                stars += rp["stargazerCount"]
                for e in rp["languages"]["edges"]:
                    k = e["node"]["name"]
                    lang[k] = (lang.get(k, (0, e["node"]["color"]))[0] + e["size"], e["node"]["color"])
            D.update(sample=False, name=u["name"] or CFG["name"], followers=u["followers"]["totalCount"],
                     repos=u["repositories"]["totalCount"], stars=stars, commits=cc["totalCommitContributions"],
                     prs=u["pullRequests"]["totalCount"], issues=u["issues"]["totalCount"],
                     contributed=u["repositoriesContributedTo"]["totalCount"],
                     created=dt.date.fromisoformat(u["createdAt"][:10]),
                     langs=sorted(((k, v[0], v[1]) for k, v in lang.items()), key=lambda x: -x[1]))
        except Exception as e:  # noqa
            print("GraphQL failed -> sample data:", e)
            weeks = None
    if weeks is None:
        weeks = sample_calendar()
        D["langs"] = [("TypeScript", 52000, "#3178c6"), ("JavaScript", 31000, "#f1e05a"), ("Python", 24000, "#3572A5"),
                      ("HTML", 9000, "#e34c26"), ("CSS", 6000, "#563d7c"), ("Shell", 2500, "#89e051")]
    D["weeks"] = weeks
    lv = levels(weeks)
    D["lv"] = lv
    days = [x for w in weeks for x in w]
    D["days"] = days
    D["total"] = sum(c for _, c in days)
    # streaks
    cur = cs = ce = None
    run, rs, longest, ls_, le_ = 0, None, 0, None, None
    for d, c in days:
        if c > 0:
            if run == 0:
                rs = d
            run += 1
            if run > longest:
                longest, ls_, le_ = run, rs, d
        else:
            run = 0
    i = len(days) - 1
    if days[i][1] == 0:
        i -= 1
    k = i
    while k >= 0 and days[k][1] > 0:
        k -= 1
    cur = i - k
    D["cur"], D["cur_range"] = cur, ((days[k + 1][0], days[i][0]) if cur else (None, None))
    D["long"], D["long_range"] = longest, (ls_, le_)
    # avatar
    try:
        if not token and os.environ.get("OFFLINE"):
            raise RuntimeError("offline")
        im = Image.open(io.BytesIO(http(f"https://avatars.githubusercontent.com/{USER}?s=460"))).convert("RGB")
        D["avatar_sample"] = False
    except Exception:
        im = placeholder_avatar()
        D["avatar_sample"] = True
    D["avatar"] = im.resize((300, 300), Image.LANCZOS)
    # achievements
    try:
        D["achievements"] = fetch_scrape_achievements()
    except Exception as e:  # noqa
        print("achievements scrape failed:", e)
    if not D["achievements"]:
        D["achievements"] = [("Pull Shark", 2), ("Quickdraw", 1), ("YOLO", 1), ("Starstruck", 1), ("Galaxy Brain", 1), ("Pair Extraordinaire", 1)]
        D["ach_sample"] = True
    else:
        D["ach_sample"] = False
    D["years"] = max(0, (TODAY - D["created"]).days / 365.25)
    return D


def rank_of(D):
    """S, A+, A, A-, B+, B from a weighted score (log-scaled)"""
    s = (math.log10(1 + D["commits"]) * 2.2 + math.log10(1 + D["prs"]) * 2 + math.log10(1 + D["issues"]) * 1.2 +
         math.log10(1 + D["stars"]) * 2 + math.log10(1 + D["followers"]) * 1.4 + math.log10(1 + D["repos"]))
    for lim, r in ((17, "S"), (14.5, "A+"), (12, "A"), (10, "A-"), (8, "B+")):
        if s >= lim:
            return r, s
    return "B", s


def fmt(x):
    return f"{x:,}"


# ───────────────────────────── helpers ─────────────────────────────
def avatar_b64(im, size, q=82):
    buf = io.BytesIO()
    im.resize((size, size), Image.LANCZOS).save(buf, "JPEG", quality=q, optimize=True)
    return base64.b64encode(buf.getvalue()).decode()


def weekly_sums(D):
    out = []
    for w in D["weeks"][-52:]:
        out.append(sum(c for _, c in w))
    while len(out) < 52:
        out.insert(0, 0)
    return out


def first_name():
    return CFG["name"].split()[0]


# ───────────────────────────── 1 · header ─────────────────────────────
@card
def header(D):
    c = Card("01-header", 1280, 540, f"{D['name']} - GitHub profile header", sample=D["sample"] or D["avatar_sample"])
    cx, cy, R = 265, 270, 118
    # --- avatar mosaic -------------------------------------------------
    nn = 24
    cell = 2 * R / nn
    small = D["avatar"].resize((nn, nn), Image.BOX)
    px = small.load()
    rnd = random.Random(3)
    tiles = []
    for j in range(nn):
        for i in range(nn):
            x, y = cx - R + i * cell, cy - R + j * cell
            if math.hypot(x + cell / 2 - cx, y + cell / 2 - cy) <= R - cell * 0.2:
                r_, g_, b_ = px[i, j]
                ang = rnd.uniform(0, 6.283)
                dist = rnd.uniform(180, 420)
                tiles.append((x, y, f"#{r_:02X}{g_:02X}{b_:02X}", math.cos(ang) * dist, math.sin(ang) * dist,
                              rnd.uniform(-240, 240), rnd.uniform(0, 1.6)))
    c.define("avclip", f'<clipPath id="avclip"><circle cx="{cx}" cy="{cy}" r="{R}"/></clipPath>')
    c.define("ring", '<linearGradient id="ringg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FF8A3D"/>'
             '<stop offset=".5" stop-color="#FFD45C"/><stop offset="1" stop-color="#8FD694"/></linearGradient>'
             '<linearGradient id="scang" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
             '<stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    c.add(f'<image class="photo" href="data:image/jpeg;base64,{avatar_b64(D["avatar"], 300)}" x="{cx - R}" y="{cy - R}" '
          f'width="{2 * R}" height="{2 * R}" clip-path="url(#avclip)" preserveAspectRatio="xMidYMid slice"/>')
    t = []
    for x, y, col, dx, dy, rot, dl in tiles:
        t.append(f'<rect class="tl" x="{n(x)}" y="{n(y)}" width="{n(cell + .4)}" height="{n(cell + .4)}" fill="{col}" '
                 f'style="--dx:{n(dx)}px;--dy:{n(dy)}px;--r:{n(rot)}deg;animation-delay:{n(dl)}s"/>')
    c.add(f'<g clip-path="url(#avclip)" style="clip-path:url(#avclip)">{"".join(t)}</g>')
    c.add(f'<g clip-path="url(#avclip)"><rect class="scan" x="{cx - R}" y="{cy - 40}" width="{2 * R}" height="80" fill="url(#scang)"/></g>')
    c.style(".photo{animation:photo 14s infinite}" + kf("photo", [(0, "opacity:0"), (36, "opacity:0"), (44, "opacity:1"), (78, "opacity:1"), (83, "opacity:0"), (100, "opacity:0")]))
    c.style(".tl{transform-box:fill-box;transform-origin:center;animation:tile 14s infinite}" + kf("tile", [
        (0, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4);animation-timing-function:cubic-bezier(.2,.8,.2,1)"),
        (18, "opacity:1;transform:none"), (38, "opacity:1"), (44, "opacity:0"), (79, "opacity:0"),
        (80, "opacity:1;transform:none;animation-timing-function:cubic-bezier(.6,0,.9,.4)"),
        (91, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4)"),
        (100, "opacity:0;transform:translate(var(--dx),var(--dy)) rotate(var(--r)) scale(.4)")]))
    c.style(".scan{animation:scan 14s infinite;opacity:0}" + kf("scan", [
        (0, "opacity:0;transform:translateY(-70px)"), (44, "opacity:0;transform:translateY(-70px)"), (46, "opacity:1"),
        (58, "opacity:1;transform:translateY(" + str(2 * R - 10) + "px)"), (60, "opacity:0;transform:translateY(" + str(2 * R) + "px)"),
        (100, "opacity:0")]))
    # --- spinning gradient ring + halo + orbit -----------------------------
    c.add(f'<g class="spin8" style="transform-origin:{cx}px {cy}px"><circle cx="{cx}" cy="{cy}" r="{R + 9}" fill="none" '
          f'stroke="url(#ringg)" stroke-width="6" stroke-dasharray="520 220" stroke-linecap="round"/></g>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{R + 9}" fill="none" stroke="{BORDER}" stroke-width="1.5"/>')
    ws = weekly_sums(D)
    mx = max(ws) or 1
    lv = levels([[(0, v)] for v in ws])
    bars = []
    for i, v in enumerate(ws):
        a = i * 360 / 52
        ln = 6 + 30 * (v / mx)
        col = HEAT[lv(v)] if v else HEAT[0]
        bars.append(f'<rect x="-2.3" y="{n(-(R + 28) - ln)}" width="4.6" height="{n(ln)}" rx="2.3" fill="{col}" '
                    f'transform="translate({cx} {cy}) rotate({n(a)})"/>')
    c.add(f'<g class="spin240" style="transform-origin:{cx}px {cy}px">{"".join(bars)}</g>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="198" fill="none" stroke="#3A3E45" stroke-width="1.4" stroke-dasharray="2 8" stroke-linecap="round"/>')
    orbit = []
    for i, s in enumerate(["python", "javascript", "typescript", "react", "nodedotjs", "mongodb", "git", "docker"]):
        a = i * math.pi / 4
        x, y = cx + 198 * math.cos(a), cy + 198 * math.sin(a)
        orbit.append(f'<g transform="translate({n(x)} {n(y)})"><g class="ccw40">{c.ball(15, s)}</g></g>')
    c.add(f'<g class="cw40" style="transform-origin:{cx}px {cy}px">{"".join(orbit)}</g>')
    c.style(".spin8{animation:spin 8s linear infinite}.spin240{animation:spin 240s linear infinite}"
            ".cw40{animation:spin 48s linear infinite}.ccw40{animation:spinr 48s linear infinite}" +
            "@keyframes spin{to{transform:rotate(360deg)}}@keyframes spinr{to{transform:rotate(-360deg)}}")
    # --- status bubble ---------------------------------------------------
    st = CFG["status"]
    sw = W(st, 13, 400, "m") + 44
    c.add(f'<g class="float" transform="translate(34 32)"><g><rect width="{n(sw)}" height="30" rx="15" fill="#1A1C20" stroke="{BORDER}"/>'
          f'<circle class="pulse" cx="16" cy="15" r="4.5" fill="{SAGE}"/>{c.M(30, 19.5, st, 13, TXT)}</g></g>')
    c.style(".float{animation:float 4s ease-in-out infinite}" + kf("float", [(0, "transform:translate(34px,32px)"), (50, "transform:translate(34px,27px)"), (100, "transform:translate(34px,32px)")]) +
            ".pulse{animation:pulse 2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}" + kf("pulse", [(0, "transform:scale(1);opacity:1"), (50, "transform:scale(1.5);opacity:.5"), (100, "transform:scale(1);opacity:1")]))
    # --- right column ------------------------------------------------------
    x0 = 540
    pw = W("~/github ", 20, 400, "m")
    c.add(c.M(x0, 92, "~/github", 20, SAGE) + c.M(x0 + pw, 92, "$", 20, TANG) + c.M(x0 + pw + W("$ ", 20, 400, "m"), 92, "whoami", 20, TXT))
    nm = D["name"]
    ns = min(70, 690 / W(nm, 1, 800))
    c.add(c.T(x0 - 3, 92 + 16 + ns * .78, nm, ns, TXT, 800, "b", ls=-1))
    # typewriter
    ty = 262
    c.add(c.M(x0, ty, ">", 28, SAGE))
    tx = x0 + W("> ", 28, 400, "m")
    roles = CFG["roles"]
    adv = W("m", 28, 400, "m")
    slot = 100 / len(roles)
    for i, role in enumerate(roles):
        s, e = i * slot, (i + 1) * slot
        wt = W(role, 28, 400, "m")
        N = len(role)
        gst = [(0, "opacity:%d" % (1 if i == 0 else 0))]
        if i > 0:
            gst += [(s - .01, "opacity:0"), (s, "opacity:1")]
        gst += [(e - .6, "opacity:1"), (e - .5, "opacity:0"), (100, "opacity:0")]
        t0, t1 = s + 1.5, s + slot * .5
        cst = [(0, "transform:translateX(0)"), (t0, f"transform:translateX(0);animation-timing-function:steps({N},end)"), (t1, f"transform:translateX({n(wt)}px)"), (100, f"transform:translateX({n(wt)}px)")]
        c.style(f".g{i}{{animation:g{i} 16s infinite}}.c{i}{{animation:c{i} 16s infinite}}" + kf(f"g{i}", gst) + kf(f"c{i}", cst))
        c.add(f'<g class="g{i}"{" opacity=\"0\"" if i else ""}>{c.M(tx, ty, role, 28, BUTTER)}'
              f'<rect class="c{i}" x="{n(tx)}" y="{ty - 28}" width="{n(wt + 24)}" height="38" fill="{BG}" style="transform:translateX({n(wt)}px)"/>'
              f'<g class="c{i}" style="transform:translateX({n(wt)}px)"><rect class="blink" x="{n(tx + 1)}" y="{ty - 24}" width="{n(adv - 3)}" height="30" fill="{TANG}"/></g></g>')
    c.style(".blink{animation:blink 1s steps(1) infinite}" + kf("blink", [(0, "opacity:1"), (50, "opacity:0"), (100, "opacity:1")]))
    # icon lines
    def stroke_icon(x, y, d, col):
        return (f'<g transform="translate({x} {y - 17})"><path class="draw" d="{d}" fill="none" stroke="{col}" stroke-width="1.7" '
                f'stroke-linecap="round" stroke-linejoin="round" pathLength="100" stroke-dasharray="100" stroke-dashoffset="0"/></g>')
    pin = "M10 1.5a6 6 0 0 0-6 6c0 4.4 6 10.2 6 10.2s6-5.8 6-10.2a6 6 0 0 0-6-6zM10 9.9a2.3 2.3 0 1 1 0-4.6 2.3 2.3 0 0 1 0 4.6z"
    cap = "M1.5 7.5 10 3.2l8.5 4.3-8.5 4.3zM5 9.6v4c0 1.6 10 1.6 10 0v-4M18.5 7.5v5"
    book = "M2 3.5h5.5A2.5 2.5 0 0 1 10 6v10.5A2.5 2.5 0 0 0 7.5 14H2zM18 3.5h-5.5A2.5 2.5 0 0 0 10 6v10.5a2.5 2.5 0 0 1 2.5-2.5H18z"
    rows = [(pin, TANG, CFG["location"], 322), (cap, BUTTER, CFG["college"], 364), (book, SAGE, CFG["learning"], 406)]
    for k, (d, col, txt, y) in enumerate(rows):
        c.add(stroke_icon(x0, y, d, col).replace('class="draw"', f'class="draw" style="animation-delay:{n(k * .25)}s"'))
        c.add(c.T(x0 + 34, y, txt, 19, TXT if k == 0 else MUTED, 500, "b"))
    c.style(".draw{animation:draw 14s infinite}" + kf("draw", [(0, "stroke-dashoffset:100"), (6, "stroke-dashoffset:0"), (90, "stroke-dashoffset:0"), (97, "stroke-dashoffset:100"), (100, "stroke-dashoffset:100")]))
    # stats
    c.add(f'<line x1="{x0}" y1="436" x2="1240" y2="436" stroke="{BORDER}"/>')
    stats = [(D["followers"], "followers", TANG), (D["stars"], "stars earned", BUTTER), (D["repos"], "repositories", SAGE), (D["total"], "contributions / yr", BLUSH)]
    for k, (v, lab, col) in enumerate(stats):
        x = x0 + k * 175
        c.add(c.T(x, 488, fmt(v), 42, col, 800, "b", cls=f"pop pop{k}"))
        c.add(c.M(x, 512, lab, 13, MUTED))
    c.style(".pop{animation:pop 14s infinite;transform-box:fill-box;transform-origin:left bottom}" +
            "".join(f".pop{k}{{animation-delay:{n(k * .15)}s}}" for k in range(4)) +
            kf("pop", [(0, "opacity:0;transform:translateY(10px)"), (5, "opacity:1;transform:none"), (92, "opacity:1"), (97, "opacity:0"), (100, "opacity:0")]))
    return c


# ───────────────────────────── 2 · about (chat) ─────────────────────────────
@card
def about(D):
    fn = first_name()
    qa = [
        ("Who are you?", f"Hey! I'm {D['name']}, a {CFG['roles'][0].lower()} based in {CFG['location']}."),
        ("What are you studying and learning?", f"{CFG['college']}. Right now: {CFG['learning'].replace('Learning ', '')}."),
        ("What's your stack?", f"Mostly {CFG['top_skills']}. I like shipping whole products, end to end."),
        ("What are you looking for?", "Internships, open-source and teams that ship. Say hi, my inbox is open!"),
    ]
    msgs = [(q if k == 0 else a, k) for q, a in qa for k in (0, 1)]
    msgs = []
    for q, a in qa:
        msgs += [(q, 0), (a, 1)]
    size, lh, padx, pady, maxw = 20, 28, 20, 14, 620
    boxes, y = [], 118
    for txt, side in msgs:
        lines = wrap(txt, size, maxw - 2 * padx, 500)
        w = max(W(l, size, 500) for l in lines) + 2 * padx
        h = len(lines) * lh + 2 * pady - 4
        boxes.append((txt, side, lines, w, h, y))
        y += h + 16
    H = int(y + 24)
    c = Card("02-about", 1280, H, "About me, as a chat conversation", sample=False)
    # header bar
    c.define("avclip2", '<clipPath id="avm"><circle cx="64" cy="52" r="24"/></clipPath>')
    c.add(f'<line x1="0" y1="92" x2="1280" y2="92" stroke="{BORDER}"/>')
    c.add(f'<image href="data:image/jpeg;base64,{avatar_b64(D["avatar"], 96)}" x="40" y="28" width="48" height="48" clip-path="url(#avm)"/>')
    c.add(f'<circle cx="64" cy="52" r="25" fill="none" stroke="{TANG}" stroke-width="2"/>')
    c.add(f'<circle class="pulse" cx="86" cy="73" r="6.5" fill="{SAGE}" stroke="{BG}" stroke-width="3"/>')
    c.add(c.T(106, 50, D["name"], 20, TXT, 700, "b"))
    c.add(c.M(106, 72, "online", 13, SAGE) + c.M(106 + W("online ", 13, 400, "m"), 72, "· usually replies in a commit", 13, MUTED))
    c.add(c.M(1240, 58, "about.chat", 13, "#6B665F", anchor="end"))
    c.style(".pulse{animation:pulse 2s ease-in-out infinite;transform-box:fill-box;transform-origin:center}" +
            kf("pulse", [(0, "transform:scale(1)"), (50, "transform:scale(1.25)"), (100, "transform:scale(1)")]) +
            "@keyframes bounce{0%,60%,100%{transform:translateY(0)}30%{transform:translateY(-6px)}}.dot{animation:bounce .9s infinite}")
    total, start, slot, ty = 22.0, 3.0, 12.0, 4.2
    for k, (txt, side, lines, w, h, y) in enumerate(boxes):
        x = 40 if side == 0 else 1240 - w
        fill, tc = ("#202328", TXT) if side == 0 else (TANG, INK)
        t = start + k * slot
        b = [f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="20" fill="{fill}"/>']
        for li, l in enumerate(lines):
            b.append(c.T(x + padx, y + pady + 18 + li * lh - 3, l, size, tc, 500, "b"))
        c.add(f'<g class="m{k}">{"".join(b)}</g>')
        c.style(f".m{k}{{animation:m{k} {total}s infinite;transform-box:fill-box;transform-origin:{'left' if side == 0 else 'right'} bottom}}" + kf(f"m{k}", [
            (0, "opacity:0"), (t + ty - .01, "opacity:0;transform:translateY(10px) scale(.94)"), (t + ty + 1.3, "opacity:1;transform:none"),
            (95, "opacity:1"), (97, "opacity:0"), (100, "opacity:0")]))
        # typing indicator
        tw = 70
        tx = x if side == 0 else 1240 - tw
        dots = "".join(f'<circle class="dot" cx="{n(tx + 20 + i * 15)}" cy="{n(y + 21)}" r="4" fill="{MUTED if side == 0 else INK}" style="animation-delay:{i * .15}s"/>' for i in range(3))
        c.add(f'<g class="t{k}" opacity="0"><rect x="{n(tx)}" y="{n(y)}" width="{tw}" height="42" rx="21" fill="{fill}"/>{dots}</g>')
        c.style(f".t{k}{{animation:t{k} {total}s infinite}}" + kf(f"t{k}", [
            (0, "opacity:0"), (t - .01, "opacity:0"), (t, "opacity:1"), (t + ty - .1, "opacity:1"), (t + ty, "opacity:0"), (100, "opacity:0")]))
    return c


# ───────────────────────────── 3 · tech stack (3D rings) ─────────────────────────────
@card
def stack(D):
    rings = CFG["rings"]
    total = sum(len(r[2]) for r in rings)
    c = Card("03-stack", 1280, 392, f"Tech stack: {total} tools on three rotating rings")
    c.add(c.T(40, 54, "Tech Stack", 26, TXT, 800, "b") + c.M(40 + W("Tech Stack ", 26, 800, "b") + 6, 54, f"· {total} tools", 14, MUTED))
    cy, rx, ry, R = 252, 158, 56, 23
    centers = [213, 640, 1067]
    tilts, dirs, periods = [-7, 5, -5], [1, -1, 1], [28, 32, 28]
    S = 36
    # one glossy ball per slug, defined once and re-used by both layers
    for _, _, items in rings:
        for slug, _l in items:
            c.define("b_" + slug, f'<g id="b_{slug}">{c.ball(R, slug)}</g>')

    def item(cx, phi, dr, T, slug, layer):
        th0 = phi
        d0 = (math.sin(th0) + 1) / 2
        x0, y0 = cx + rx * math.cos(th0), cy + ry * math.sin(th0)
        pos, sc, op = [], [], []
        for k in range(S + 1):
            th = phi + dr * 2 * math.pi * k / S
            d = (math.sin(th) + 1) / 2
            pos.append(f"{n(cx + rx * math.cos(th))},{n(cy + ry * math.sin(th))}")
            sc.append(f"{.74 + .4 * d:.3f}")
            op.append(f"{.45 + .55 * d:.2f}")
        a = (f'<animateTransform attributeName="transform" type="translate" dur="{T}s" repeatCount="indefinite" values="{";".join(pos)}"/>'
             f'<animateTransform attributeName="transform" type="scale" additive="sum" dur="{T}s" repeatCount="indefinite" values="{";".join(sc)}"/>'
             f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" values="{";".join(op)}"/>')
        return (f'<g transform="translate({n(x0)} {n(y0)}) scale({.74 + .4 * d0:.3f})" opacity="{.45 + .55 * d0:.2f}">'
                f'<use href="#b_{slug}"/>{c.smil(a)}</g>')

    for ri, (title, col, items) in enumerate(rings):
        cx, tilt, dr, T = centers[ri], tilts[ri], dirs[ri], periods[ri]
        cnt = len(items)
        c.define(f"clipb{ri}", f'<clipPath id="cb{ri}"><rect x="{cx - rx - 60}" y="{cy - ry - 70}" width="{2 * rx + 120}" height="{ry + 70}"/></clipPath>'
                 f'<clipPath id="cf{ri}"><rect x="{cx - rx - 60}" y="{cy}" width="{2 * rx + 120}" height="{ry + 70}"/></clipPath>')
        back = "".join(item(cx, 2 * math.pi * j / cnt, dr, T, s, "b") for j, (s, _) in enumerate(items))
        front = "".join(item(cx, 2 * math.pi * j / cnt, dr, T, s, "f") for j, (s, _) in enumerate(items))
        c.add(f'<g transform="rotate({tilt} {cx} {cy})">'
              f'<ellipse cx="{cx}" cy="{cy + 34}" rx="{rx + 20}" ry="{ry + 8}" fill="#000" opacity=".35"/>'
              f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="{col}" opacity=".05"/>'
              f'<g clip-path="url(#cb{ri})">{back}</g>'
              f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="{col}" stroke-opacity=".55" stroke-width="1.6"/>'
              f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="5" stroke-dasharray="1 9"/>'
              f'<g clip-path="url(#cf{ri})">{front}</g></g>')
        c.add(c.M(cx, 118, title, 15, col, anchor="middle", ls=1) + c.M(cx, 138, f"{cnt} tools", 12, "#6B665F", anchor="middle"))
    return c


# ───────────────────────────── 4 · stats + languages (half cards) ─────────────────────────────
def shade(col, k):
    return lerp_hex(col, "#000000", k) if k > 0 else lerp_hex(col, "#FFFFFF", -k)


@card
def stats_and_langs(D):
    out = []
    # ---------------- GitHub stats: isometric log-scaled bars + rank coin ----------------
    c = Card("04a-stats", 630, 400, "GitHub stats as isometric 3D bars and a rank coin", sample=D["sample"])
    c.add(c.T(32, 54, "GitHub Stats", 26, TXT, 800, "b"))
    c.add(c.M(32, 76, "log-scaled · last 12 months + all time", 12, MUTED))
    metrics = [("commits", D["commits"], TANG), ("PRs", D["prs"], BUTTER), ("issues", D["issues"], SAGE),
               ("stars", D["stars"], BLUSH), ("followers", D["followers"], TANG), ("repos", D["repos"], BUTTER)]
    vmax = max(v for _, v, _ in metrics) or 1
    a, sp, H = 30, 50, 96
    ux, uy = 0.866, -0.5
    vx, vy = -0.866, -0.5
    B0 = (62, 330)

    def P(s, t):
        return (B0[0] + s * ux + t * vx, B0[1] + s * uy + t * vy)

    L = (len(metrics) - 1) * sp + a
    slab = [P(-18, -18), P(L + 18, -18), P(L + 18, a + 18), P(-18, a + 18)]
    c.add('<polygon points="%s" fill="#15171A" stroke="%s"/>' % (" ".join(f"{n(x)},{n(y)}" for x, y in slab), BORDER))
    grid = []
    for k in range(0, int(L) + 1, 20):
        p1, p2 = P(k, -18), P(k, a + 18)
        grid.append(f'<line x1="{n(p1[0])}" y1="{n(p1[1])}" x2="{n(p2[0])}" y2="{n(p2[1])}" stroke="#1F2226"/>')
    c.add("".join(grid))
    T = 12
    for i, (lab, v, col) in reversed(list(enumerate(metrics))):
        h = 12 + H * math.log10(1 + v) / math.log10(1 + vmax) if v > 0 else 6
        s0 = i * sp
        near, right, left, far = P(s0, 0), P(s0 + a, 0), P(s0, a), P(s0 + a, a)
        # (near/right/left/far in screen coords) ; faces for height hh
        def faces(hh):
            nr, rt, lf, fr = [(x, y - hh) for x, y in (near, right, left, far)]
            return (f"{n(near[0])},{n(near[1])} {n(left[0])},{n(left[1])} {n(lf[0])},{n(lf[1])} {n(nr[0])},{n(nr[1])}",
                    f"{n(near[0])},{n(near[1])} {n(right[0])},{n(right[1])} {n(rt[0])},{n(rt[1])} {n(nr[0])},{n(nr[1])}",
                    f"{n(nr[0])},{n(nr[1])} {n(lf[0])},{n(lf[1])} {n(fr[0])},{n(fr[1])} {n(rt[0])},{n(rt[1])}")
        f0, f1 = faces(0.01), faces(h)
        g0 = i * 0.025
        kt = [0, g0 + .02, g0 + .2, .88, .96, 1]
        kt = [min(1, x) for x in kt]
        kts = ";".join(f"{x:.3f}" for x in kt)
        ks = "0 0 1 1;0 0 1 1;.2 .8 .3 1;0 0 1 1;0 0 1 1"

        def anim(pts0, pts1):
            return c.smil(f'<animate attributeName="points" dur="{T}s" repeatCount="indefinite" calcMode="spline" keyTimes="{kts}" '
                          f'keySplines="{ks}" values="{pts0};{pts0};{pts1};{pts1};{pts0};{pts0}"/>')
        c.add(f'<polygon points="{f1[0]}" fill="{shade(col, .32)}">{anim(f0[0], f1[0])}</polygon>'
              f'<polygon points="{f1[1]}" fill="{shade(col, .5)}">{anim(f0[1], f1[1])}</polygon>'
              f'<polygon points="{f1[2]}" fill="{shade(col, -.18)}">{anim(f0[2], f1[2])}</polygon>')
        # value pops on top
        tx, ty = (near[0], near[1] - h - a - 8)
        vals = c.smil(f'<animateTransform attributeName="transform" type="translate" dur="{T}s" repeatCount="indefinite" calcMode="spline" '
                      f'keyTimes="{kts}" keySplines="{ks}" values="0 {n(h)};0 {n(h)};0 0;0 0;0 {n(h)};0 {n(h)}"/>'
                      f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" keyTimes="{kts}" values="0;0;1;1;0;0"/>')
        c.add(f'<g>{c.T(tx, ty, fmt(v), 17, TXT, 800, "b", anchor="middle")}{vals}</g>')
        c.add(c.M(near[0] + 6, near[1] + 28, lab, 11, MUTED, anchor="middle"))
    # rank coin
    rk, score = rank_of(D)
    cx, cy, r = 506, 196, 70
    c.define("gold", '<linearGradient id="gold" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFE9A0"/><stop offset=".45" stop-color="#FFC94A"/>'
             '<stop offset="1" stop-color="#C98A1B"/></linearGradient><linearGradient id="goldedge" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#8A5A0C"/>'
             '<stop offset=".5" stop-color="#E9AE35"/><stop offset="1" stop-color="#8A5A0C"/></linearGradient>')
    rim = (f'<circle cx="{cx}" cy="{cy + 10}" r="{r}" fill="url(#goldedge)"/><rect x="{cx - r}" y="{cy}" width="{2 * r}" height="10" fill="url(#goldedge)"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="url(#gold)" stroke="#FFF3C4" stroke-width="2"/>'
           f'<circle cx="{cx}" cy="{cy}" r="{r - 10}" fill="none" stroke="#B97E14" stroke-width="2" stroke-dasharray="3 5"/>'
           f'<path d="M{cx - 48} {cy - 28}A{r - 8} {r - 8} 0 0 1 {cx + 10} {cy - 62}" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="5" stroke-linecap="round"/>')
    front = rim + c.T(cx + 2, cy + 26 + 2, rk, 74 if len(rk) == 1 else 62, "#FFF1BF", 800, "b", anchor="middle", extra=' opacity=".7"') + \
        c.T(cx, cy + 26, rk, 74 if len(rk) == 1 else 62, "#6A4306", 800, "b", anchor="middle")
    star = " ".join(f"{n(cx + (30 if k % 2 == 0 else 13) * math.sin(k * math.pi / 5))},{n(cy - 6 - (30 if k % 2 == 0 else 13) * math.cos(k * math.pi / 5))}" for k in range(10))
    back = rim + f'<polygon points="{star}" fill="#6A4306"/>' + c.M(cx, cy + 46, "GITHUB RANK", 12, "#6A4306", anchor="middle", ls=1.5)
    c.add(f'<g class="coinf"><g class="cfr" style="transform-origin:{cx}px {cy}px">{front}</g><g class="cbk" style="transform-origin:{cx}px {cy}px;transform:scaleX(0)">{back}</g></g>')
    c.style(".coinf{animation:cfloat 4s ease-in-out infinite}" + kf("cfloat", [(0, "transform:translateY(0)"), (50, "transform:translateY(-6px)"), (100, "transform:translateY(0)")]) +
            ".cfr{animation:cfr 12s infinite}.cbk{animation:cbk 12s infinite}" +
            kf("cfr", [(0, "transform:scaleX(1)"), (46, "transform:scaleX(1)"), (50, "transform:scaleX(0)"), (96, "transform:scaleX(0)"), (100, "transform:scaleX(1)")]) +
            kf("cbk", [(0, "transform:scaleX(0)"), (50, "transform:scaleX(0)"), (54, "transform:scaleX(1)"), (96, "transform:scaleX(1)"), (100, "transform:scaleX(0)")]))
    c.add(c.M(cx, cy + 112, f"rank {rk} · score {score:.1f}", 12, MUTED, anchor="middle"))
    c.add(c.M(cx, cy + 130, f"{D['contributed']} repos contributed to", 12, "#6B665F", anchor="middle"))
    out.append(c)

    # ---------------- Most used languages: tilted 3D donut ----------------
    c = Card("04b-languages", 630, 400, "Most used languages as a tilted 3D donut", sample=D["sample"])
    c.add(c.T(32, 54, "Most Used Languages", 26, TXT, 800, "b"))
    c.add(c.M(32, 76, "by bytes across public repos", 12, MUTED))
    langs = D["langs"][:]
    tot = sum(b for _, b, _ in langs) or 1
    top = langs[:5]
    rest = sum(b for _, b, _ in langs[5:])
    rows = [(nm, b) for nm, b, _ in top] + ([("Other", rest)] if rest else [])
    cols = [TANG, BUTTER, SAGE, BLUSH, "#D9C6A5", "#B26B4A"]
    cx, cy, rx, ry, ix, iy, dp = 200, 212, 140, 72, 68, 35, 28
    a0 = -math.pi / 2
    slices = []
    for i, (nm, b) in enumerate(rows):
        a1 = a0 + 2 * math.pi * b / tot
        slices.append((nm, b, a0, a1, cols[i % len(cols)]))
        a0 = a1

    def arc(rx_, ry_, s, e, dy=0, steps=None):
        steps = steps or max(2, int(abs(e - s) / 0.08))
        return [(cx + rx_ * math.cos(s + (e - s) * k / steps), cy + ry_ * math.sin(s + (e - s) * k / steps) + dy) for k in range(steps + 1)]

    def poly(pts, fill, extra=""):
        return f'<polygon points="{" ".join(f"{n(x)},{n(y)}" for x, y in pts)}" fill="{fill}"{extra}/>'
    SL = 12.0
    c.add(f'<ellipse cx="{cx}" cy="{cy + dp + 16}" rx="{rx + 14}" ry="{ry + 8}" fill="#000" opacity=".4"/>')
    for i, (nm, b, s, e, col) in enumerate(slices):
        g = []
        # inner far wall (visible through the hole): inner ellipse where sin<0
        for lo, hi, isinner in ((0, math.pi, False), (math.pi, 2 * math.pi, True)):
            ss, ee = max(s, lo), min(e, hi)
            # normalise angle into [0,2pi) windows
            for off in (0, 2 * math.pi, -2 * math.pi):
                ss2, ee2 = max(s + off, lo), min(e + off, hi)
                if ee2 - ss2 > 1e-4:
                    if not isinner:
                        o = arc(rx, ry, ss2, ee2)
                        g.append(poly(o + [(x, y + dp) for x, y in reversed(o)], shade(col, .38)))
                    else:
                        o = arc(ix, iy, ss2, ee2)
                        g.insert(0, poly(o + [(x, y + dp) for x, y in reversed(o)], shade(col, .55)))
        o, inn = arc(rx, ry, s, e), arc(ix, iy, s, e)
        g.append(poly(o + list(reversed(inn)), col, f' stroke="{BG}" stroke-width="1.2" stroke-linejoin="round"'))
        st = 2 + i * 4.2
        stops = [(0, "opacity:0;transform:translateY(-80px)"), (st, "opacity:0;transform:translateY(-80px);animation-timing-function:cubic-bezier(.3,1.4,.5,1)"),
                 (st + 5, "opacity:1;transform:translateY(0)")]
        if i == 0:
            stops += [(58, "transform:translateY(0);animation-timing-function:ease-out"), (64, "transform:translateY(-14px)"), (78, "transform:translateY(-14px);animation-timing-function:ease-in"), (84, "transform:translateY(0)")]
        stops += [(94, "opacity:1;transform:translateY(0)"), (97, "opacity:0;transform:translateY(0)"), (100, "opacity:0;transform:translateY(-80px)")]
        c.style(f".sl{i}{{animation:sl{i} {SL}s infinite}}" + kf(f"sl{i}", stops))
        c.add(f'<g class="sl{i}">{"".join(g)}</g>')
    pct0 = 100 * rows[0][1] / tot
    c.add(c.T(cx, cy + 10, f"{pct0:.0f}%", 26, TXT, 800, "b", anchor="middle") + c.M(cx, cy + 28, rows[0][0], 11, MUTED, anchor="middle"))
    # legend
    lx, ly = 392, 118
    for i, (nm, b, s, e, col) in enumerate(slices):
        y = ly + i * 40
        c.add(f'<rect x="{lx}" y="{y - 12}" width="14" height="14" rx="4" fill="{col}"/>')
        c.add(c.T(lx + 26, y, nm, 17, TXT, 700, "b") + c.M(598, y, f"{100 * b / tot:.1f}%", 14, MUTED, anchor="end"))
        c.add(f'<rect x="{lx + 26}" y="{y + 8}" width="{n(172 * b / tot / (slices[0][1] / tot))}" height="4" rx="2" fill="{col}" opacity=".85"/>')
    out.append(c)
    return out


def dfmt(d):
    return d.strftime("%b ") + str(d.day) + d.strftime(", %Y")


# ───────────────────────────── 5 · streak ─────────────────────────────
@card
def streak(D):
    c = Card("05-streak", 1280, 310, "Contribution streak", sample=D["sample"])
    days = D["days"]
    cols = [213, 640, 1067]
    c.add(f'<line x1="426" y1="48" x2="426" y2="262" stroke="{BORDER}"/><line x1="853" y1="48" x2="853" y2="262" stroke="{BORDER}"/>')
    # total
    rng = f"{dfmt(days[0][0])} – Present"
    c.add(c.T(cols[0], 148, fmt(D["total"]), 66, TANG, 800, "b", anchor="middle", cls="pop p0"))
    c.add(c.T(cols[0], 196, "Total Contributions", 21, TXT, 700, "b", anchor="middle") + c.M(cols[0], 224, rng, 13, MUTED, anchor="middle"))
    # current streak ring + flame
    cx, cy, r = cols[1], 124, 72
    f = min(1.0, D["cur"] / max(1, D["long"]))
    c.define("flg", '<linearGradient id="ringg2" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#FFD45C"/><stop offset="1" stop-color="#FF8A3D"/></linearGradient>'
             '<linearGradient id="flameg" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#FF8A3D"/><stop offset="1" stop-color="#FFD45C"/></linearGradient>')
    c.add(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="#1F2226" stroke-width="10"/>')
    c.add(f'<circle class="pring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="url(#ringg2)" stroke-width="10" stroke-linecap="round" '
          f'pathLength="100" stroke-dasharray="100" stroke-dashoffset="{n(100 * (1 - f))}" transform="rotate(-90 {cx} {cy})"/>')
    c.style(".pring{animation:pring 12s infinite}" + kf("pring", [(0, "stroke-dashoffset:100"), (14, f"stroke-dashoffset:{n(100 * (1 - f))}"), (92, f"stroke-dashoffset:{n(100 * (1 - f))}"), (97, "stroke-dashoffset:100"), (100, "stroke-dashoffset:100")]))
    fx, fy, fs = cx - 22, cy - 58, 44 / 24
    flame_o = "M12 1.5c.9 4.2 5.6 6.2 5.6 11.6a5.6 5.6 0 0 1-11.2 0c0-2.3 1-3.8 2.3-5 .1 2 .9 3.2 2.1 3.4-1-3.4-.2-6.6 1.2-10z"
    flame_i = "M12 11.5c.6 2.1 2.8 3.1 2.8 5.4a2.8 2.8 0 0 1-5.6 0c0-1.3.8-2.1 1.3-2.8.4.7.9 1 1.2 1-.3-1.6 0-2.6.3-3.6z"
    c.add(f'<g transform="translate({n(fx)} {n(fy)}) scale({n(fs)})"><g class="flame"><path d="{flame_o}" fill="url(#flameg)"/>'
          f'<path class="flame2" d="{flame_i}" fill="#FFF3C4"/></g></g>')
    c.style(".flame{animation:flick 1.3s ease-in-out infinite;transform-box:fill-box;transform-origin:50% 100%}.flame2{animation:flick 0.9s ease-in-out infinite reverse;transform-box:fill-box;transform-origin:50% 100%}" +
            kf("flick", [(0, "transform:scale(1,1) skewX(0)"), (25, "transform:scale(.94,1.07) skewX(-3deg)"), (50, "transform:scale(1.04,.95) skewX(2deg)"), (75, "transform:scale(.96,1.05) skewX(-2deg)"), (100, "transform:scale(1,1) skewX(0)")]))
    c.add(c.T(cx, cy + 40, str(D["cur"]), 46, TXT, 800, "b", anchor="middle", cls="pop p1") + c.M(cx, cy + 58, "days", 12, MUTED, anchor="middle"))
    cr = D["cur_range"]
    c.add(c.T(cx, 240, "Current Streak", 21, TXT, 700, "b", anchor="middle"))
    c.add(c.M(cx, 266, f"{dfmt(cr[0])} – {dfmt(cr[1])}" if cr[0] else "start one today", 13, MUTED, anchor="middle"))
    # longest
    lr = D["long_range"]
    c.add(c.T(cols[2], 148, str(D["long"]), 66, SAGE, 800, "b", anchor="middle", cls="pop p2"))
    c.add(c.T(cols[2], 196, "Longest Streak", 21, TXT, 700, "b", anchor="middle") + c.M(cols[2], 224, f"{dfmt(lr[0])} – {dfmt(lr[1])}" if lr[0] else "–", 13, MUTED, anchor="middle"))
    c.add(c.M(cols[0], 148 + 76, "", 1))
    c.style(".pop{animation:spop 12s infinite;transform-box:fill-box;transform-origin:center}.p1{animation-delay:.15s}.p2{animation-delay:.3s}" +
            kf("spop", [(0, "opacity:0;transform:scale(.7)"), (6, "opacity:1;transform:scale(1.06)"), (9, "transform:scale(1)"), (92, "opacity:1"), (97, "opacity:0"), (100, "opacity:0")]))
    return c


# ───────────────────────────── 6 · contribution tetris ─────────────────────────────
@card
def tetris(D):
    weeks, lv = D["weeks"], D["lv"]
    cell, gap = 18, 3
    pitch = cell + gap
    ncol = len(weeks)
    x0, gy = (1280 - ncol * pitch) // 2 + 14, 216
    c = Card("06-tetris", 1280, 440, "Contribution Tetris: a year of contributions dropping in like blocks", sample=D["sample"])
    c.add(c.T(40, 54, "Contribution Tetris", 26, TXT, 800, "b"))
    best = max(((cnt, d) for d, cnt in D["days"]), key=lambda x: x[0])
    c.add(c.M(40, 78, f"{fmt(D['total'])} contributions in the last year · busiest day {dfmt(best[1])} ({best[0]})", 12, MUTED))
    TT = 16.0
    pc = lambda t: 100 * t / TT  # seconds -> percent
    colT = 0.13
    t0 = 0.6
    # ---- per-column keyframes ----
    css = [".cl{transform-box:fill-box;transform-origin:center}"]
    for i in range(ncol):
        ti = t0 + i * colT
        tc = 12.4 + i * 0.02
        css.append(f".c{i}{{animation:k{i} {TT}s infinite}}")
        css.append(kf(f"k{i}", [
            (0, "opacity:0;transform:translateY(var(--y0)) scale(1)"),
            (pc(ti), "opacity:0;transform:translateY(var(--y0)) scale(1);animation-timing-function:cubic-bezier(.55,0,1,.5)"),
            (pc(ti + .01), "opacity:1;transform:translateY(var(--y0)) scale(1);animation-timing-function:cubic-bezier(.55,0,1,.5)"),
            (pc(ti + .34), "opacity:1;transform:translateY(0) scale(1);animation-timing-function:ease-out"),
            (pc(ti + .46), "transform:translateY(-8px) scale(1);animation-timing-function:ease-in"),
            (pc(ti + .58), "transform:translateY(0) scale(1)"),
            (pc(tc), "opacity:1;transform:scale(1);animation-timing-function:ease-in"),
            (pc(tc + .45), "opacity:1;transform:scale(1.4)"),
            (pc(tc + 1.0), "opacity:0;transform:scale(0)"),
            (100, "opacity:0;transform:scale(0)")]))
    for r in range(7):
        css.append(f".r{r}{{--y0:{-(r * pitch + 74)}px}}")
    c.style("".join(css))
    # ---- grid ----
    rects, overlay = [], []
    for i, wk in enumerate(weeks):
        for r, (d, cnt) in enumerate(wk):
            x, y = x0 + i * pitch, gy + r * pitch
            col = HEAT[lv(cnt)]
            rects.append(f'<rect class="cl c{i} r{r}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{col}"/>')
            if cnt > 0:
                overlay.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3.5"/>')
    c.add("".join(rects))
    # sweep via mask
    c.define("sw", f'<linearGradient id="swg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#000"/><stop offset=".5" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
             f'<mask id="swm" maskUnits="userSpaceOnUse" x="0" y="{gy - 4}" width="1280" height="{7 * pitch + 8}"><rect class="swp" x="-200" y="{gy - 4}" width="200" height="{7 * pitch + 8}" fill="url(#swg)" transform="skewX(-18)"/></mask>')
    c.add(f'<g mask="url(#swm)" fill="#fff" opacity=".5">{"".join(overlay)}</g>')
    c.style(".swp{animation:swp 16s infinite;transform-box:view-box}" + kf("swp", [(0, "transform:translateX(0) skewX(-18deg)"), (pc(9.4), "transform:translateX(0) skewX(-18deg);animation-timing-function:ease-in-out"), (pc(11.8), "transform:translateX(1500px) skewX(-18deg)"), (100, "transform:translateX(1500px) skewX(-18deg)")]))
    # labels
    for r, nm in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        c.add(c.M(x0 - 10, gy + r * pitch + 13, nm, 11, MUTED, anchor="end"))
    last_m, last_x = None, -99
    for i, wk in enumerate(weeks):
        d = wk[0][0]
        if d.month != last_m and i - last_x >= 3 and d.day <= 21 or (last_m is None):
            if last_m is None or d.month != last_m:
                c.add(c.M(x0 + i * pitch, gy - 12, d.strftime("%b"), 11, MUTED))
                last_m, last_x = d.month, i
    # busiest-day tooltip
    for i, wk in enumerate(weeks):
        for r, (d, cnt) in enumerate(wk):
            if d == best[1]:
                bx, by = x0 + i * pitch + cell / 2, gy + r * pitch
                msg = f"{best[0]} contributions · {dfmt(d)}"
                tw = W(msg, 12, 400, "m") + 24
                tx = min(max(bx - tw / 2, 20), 1260 - tw)
                below = r < 2
                ty = by + cell + 12 if below else by - 40
                ptr = (f"{n(bx - 6)},{n(ty - 0.5 if below else ty + 28)} {n(bx + 6)},{n(ty - 0.5 if below else ty + 28)} {n(bx)},{n(ty - 7 if below else ty + 35)}")
                c.add(f'<g class="tip"><rect x="{n(tx)}" y="{n(ty)}" width="{n(tw)}" height="28" rx="8" fill="#1F2226" stroke="{TANG}"/>'
                      f'<polygon points="{ptr}" fill="#1F2226" stroke="{TANG}" stroke-linejoin="round"/>'
                      f'<polygon points="{ptr}" fill="#1F2226"/>{c.M(tx + 12, ty + 18.5, msg, 12, TXT)}</g>')
                c.add(f'<rect x="{n(bx - cell / 2 - 2)}" y="{n(by - 2)}" width="{cell + 4}" height="{cell + 4}" rx="5" fill="none" stroke="{TANG}" stroke-width="2" class="tipb"/>')
    c.style(".tip,.tipb{animation:tip 16s infinite}" + kf("tip", [(0, "opacity:0"), (pc(9.0), "opacity:0"), (pc(9.6), "opacity:1"), (pc(12.0), "opacity:1"), (pc(12.4), "opacity:0"), (100, "opacity:0")]))
    # today pulse
    tx_, ty_ = x0 + (ncol - 1) * pitch, gy + (len(weeks[-1]) - 1) * pitch
    c.add(f'<g class="today"><rect class="pr" x="{tx_ - 2}" y="{ty_ - 2}" width="{cell + 4}" height="{cell + 4}" rx="5" fill="none" stroke="{TANG}" stroke-width="2"/></g>')
    c.style(".today{animation:tip 16s infinite}.pr{animation:pr 1.6s ease-out infinite;transform-box:fill-box;transform-origin:center}" + kf("pr", [(0, "transform:scale(1);opacity:1"), (100, "transform:scale(2.2);opacity:0")]))
    # ---- crane ----
    rail_y = 112
    c.add(f'<rect x="{x0 - 14}" y="{rail_y - 8}" width="{ncol * pitch + 28}" height="8" rx="3" fill="#2B2F35"/>'
          f'<rect x="{x0 - 14}" y="{rail_y}" width="8" height="{gy - rail_y - 8}" fill="#202328"/><rect x="{x0 + ncol * pitch + 6}" y="{rail_y}" width="8" height="{gy - rail_y - 8}" fill="#202328"/>')
    xa, xb = x0 + cell / 2, x0 + (ncol - 1) * pitch + cell / 2
    stops = [(0, "transform:translateX(0)"), (pc(t0), "transform:translateX(0);animation-timing-function:linear"),
             (pc(t0 + (ncol - 1) * colT), f"transform:translateX({n(xb - xa)}px);animation-timing-function:ease-in-out"),
             (pc(t0 + (ncol - 1) * colT + 2.2), "transform:translateX(0)"), (100, "transform:translateX(0)")]
    blk_y = gy - 64
    c.add(f'<g class="crane" style="transform:translateX(0)"><g transform="translate({n(xa)} 0)">'
          f'<rect x="-22" y="{rail_y - 20}" width="44" height="18" rx="4" fill="{BUTTER}"/><rect x="-14" y="{rail_y - 4}" width="28" height="6" rx="2" fill="#C9A233"/>'
          f'<line x1="0" y1="{rail_y + 2}" x2="0" y2="{blk_y - 10}" stroke="#6B665F" stroke-width="2" stroke-dasharray="4 3"/>'
          f'<rect x="-13" y="{blk_y - 12}" width="26" height="8" rx="2" fill="#C9A233"/>'
          f'<path d="M-12 {blk_y - 4}l-3 12M12 {blk_y - 4}l3 12" stroke="#C9A233" stroke-width="3" stroke-linecap="round"/>'
          f'<g class="held"><rect x="-9" y="{blk_y}" width="{cell}" height="{cell}" rx="3.5" fill="{BUTTER}"/></g></g></g>')
    c.style(".crane{animation:crane 16s infinite}" + kf("crane", stops) +
            ".held{animation:held 16s infinite}" + kf("held", [(0, "opacity:1"), (pc(t0 + (ncol - 1) * colT + .3), "opacity:1"), (pc(t0 + (ncol - 1) * colT + .5), "opacity:0"), (pc(t0 + (ncol - 1) * colT + 2.2), "opacity:0"), (pc(t0 + (ncol - 1) * colT + 2.3), "opacity:1"), (100, "opacity:1")]))
    # ---- legend ----
    ly = gy + 7 * pitch + 30
    c.add(c.M(x0, ly + 11, f"{D['years']:.1f} years on GitHub · {D['commits']} commits", 12, MUTED))
    lxx = x0 + ncol * pitch - (6 * pitch + 78)
    c.add(c.M(lxx, ly + 11, "Less", 12, MUTED, anchor="end"))
    for k in range(6):
        c.add(f'<rect x="{lxx + 10 + k * pitch}" y="{ly}" width="{cell}" height="{cell}" rx="3.5" fill="{HEAT[k]}"/>')
    c.add(c.M(lxx + 10 + 6 * pitch + 4, ly + 11, "More", 12, MUTED))
    return c


# ───────────────────────────── 7 · activity (3D ribbon) ─────────────────────────────
@card
def activity(D):
    days = D["days"][-60:]
    cnts = [x for _, x in days]
    mx = max(cnts) or 1
    c = Card("07-activity", 1280, 410, "Contribution activity over the last 60 days as a 3D ribbon", sample=D["sample"])
    c.add(c.T(40, 54, "Contribution Activity", 26, TXT, 800, "b"))
    c.add(c.M(40, 78, f"last 60 days · {sum(cnts)} contributions · peak {mx}", 12, MUTED))
    base, xa, xb, dxo, dyo, Hm = 336, 90, 1150, 40, -24, 190
    step = (xb - xa) / (len(days) - 1)
    F = [(xa + i * step, base - (8 + Hm * v / mx)) for i, v in enumerate(cnts)]
    Bk = [(x + dxo, y + dyo) for x, y in F]
    # floor
    fl = []
    for k in range(5):
        o = k / 4
        fl.append(f'<line x1="{n(xa + dxo * o)}" y1="{n(base + dyo * o)}" x2="{n(xb + dxo * o)}" y2="{n(base + dyo * o)}" stroke="#23262B"/>')
    for i in range(0, len(days), 6):
        x = xa + i * step
        fl.append(f'<line x1="{n(x)}" y1="{base}" x2="{n(x + dxo)}" y2="{base + dyo}" stroke="#23262B"/>')
    c.add(f'<polygon points="{xa},{base} {xb},{base} {xb + dxo},{base + dyo} {xa + dxo},{base + dyo}" fill="#131518"/>' + "".join(fl))
    c.define("fface", f'<linearGradient id="fface" gradientUnits="userSpaceOnUse" x1="0" y1="{base - Hm - 10}" x2="0" y2="{base}"><stop offset="0" stop-color="#FF8A3D"/><stop offset="1" stop-color="#6B3410"/></linearGradient>')
    roofs = []
    for i in range(len(days) - 1):
        h = (F[i][1] + F[i + 1][1]) / 2
        t = 1 - (base - h) / (Hm + 8)
        col = lerp_hex(BUTTER, TANG, max(0, min(1, 1 - t)))
        roofs.append(f'<polygon points="{n(F[i][0])},{n(F[i][1])} {n(F[i + 1][0])},{n(F[i + 1][1])} {n(Bk[i + 1][0])},{n(Bk[i + 1][1])} {n(Bk[i][0])},{n(Bk[i][1])}" fill="{col}" stroke="{col}" stroke-width=".6"/>')
    front = " ".join(f"{n(x)},{n(y)}" for x, y in F) + f" {n(xb)},{base} {n(xa)},{base}"
    cap = f"{n(F[-1][0])},{n(F[-1][1])} {n(Bk[-1][0])},{n(Bk[-1][1])} {n(Bk[-1][0])},{n(base + dyo)} {n(F[-1][0])},{base}"
    ridge = "M" + " L".join(f"{n(x)} {n(y)}" for x, y in F)
    c.add(f'<g class="rise" style="transform-origin:0 {base}px">{"".join(roofs)}<polygon points="{cap}" fill="#8A4416"/>'
          f'<polygon points="{front}" fill="url(#fface)"/><path d="{ridge}" fill="none" stroke="#FFE7A8" stroke-width="2" stroke-linejoin="round"/></g>')
    c.style(".rise{animation:rise 12s infinite}" + kf("rise", [(0, "transform:scaleY(.02);animation-timing-function:cubic-bezier(.2,.9,.2,1)"), (20, "transform:scaleY(1)"), (90, "transform:scaleY(1);animation-timing-function:ease-in"), (97, "transform:scaleY(.02)"), (100, "transform:scaleY(.02)")]))
    # dot riding the ridge
    path = "M" + " L".join(f"{n(x)} {n(y)}" for x, y in F)
    dot = (f'<g class="dotg"><circle r="12" fill="{BUTTER}" opacity=".25"/><circle r="5.5" fill="#FFF3C4" stroke="{BUTTER}" stroke-width="2"/>'
           f'{c.smil(f"""<animateMotion dur="12s" repeatCount="indefinite" calcMode="linear" keyPoints="0;0;1;1" keyTimes="0;.2;.9;1" path="{path}"/>""")}</g>')
    c.add(dot)
    c.style(".dotg{animation:dotv 12s infinite}" + kf("dotv", [(0, "opacity:0"), (19, "opacity:0"), (21, "opacity:1"), (90, "opacity:1"), (92, "opacity:0"), (100, "opacity:0")]))
    # peak tag
    pi = cnts.index(mx)
    px, py = F[pi]
    msg = f"peak · {mx} on {days[pi][0].strftime('%b')} {days[pi][0].day}"
    tw = W(msg, 12, 400, "m") + 24
    tx = min(max(px - tw / 2, 20), 1260 - tw)
    c.add(f'<g class="peak"><line x1="{n(px)}" y1="{n(py - 6)}" x2="{n(px)}" y2="{n(py - 22)}" stroke="{BUTTER}"/><rect x="{n(tx)}" y="{n(py - 50)}" width="{n(tw)}" height="28" rx="8" fill="#1F2226" stroke="{BUTTER}"/>'
          f'{c.M(tx + 12, py - 31.5, msg, 12, TXT)}</g>')
    c.style(".peak{animation:peak 12s infinite}" + kf("peak", [(0, "opacity:0;transform:translateY(8px)"), (20, "opacity:0;transform:translateY(8px)"), (25, "opacity:1;transform:none"), (90, "opacity:1"), (94, "opacity:0"), (100, "opacity:0")]))
    # axis labels
    for i in (0, 15, 30, 45, 59):
        d = days[i][0]
        c.add(c.M(xa + i * step, base + 26, f"{d.strftime('%b')} {d.day}", 11, MUTED, anchor="middle"))
    return c


# ───────────────────────────── 8 · trophy cabinet ─────────────────────────────
METAL = {
    "gold": ["#6E4A0A", "#D9A02E", "#FFF1B8", "#D9A02E", "#6E4A0A"],
    "silver": ["#5E636B", "#B9BEC6", "#F7F9FB", "#B9BEC6", "#5E636B"],
    "bronze": ["#53301A", "#B06A33", "#F2BE91", "#B06A33", "#53301A"],
}
TIER_NAME = ["bronze", "silver", "gold"]


@card
def trophies(D):
    spec = [  # label, value, (bronze, silver, gold), colour
        ("Commits", D["commits"], (100, 500, 1000)),
        ("Stars", D["stars"], (5, 25, 100)),
        ("Pull Requests", D["prs"], (10, 50, 100)),
        ("Repositories", D["repos"], (5, 15, 30)),
        ("Followers", D["followers"], (10, 50, 100)),
        ("Issues", D["issues"], (10, 25, 50)),
        ("Years on GitHub", int(D["years"]), (1, 3, 5)),
    ]
    c = Card("08-trophies", 1280, 470, "Trophy cabinet: seven auto-ranked 3D trophies", sample=D["sample"])
    c.add(c.T(40, 54, "Trophy Cabinet", 26, TXT, 800, "b") + c.M(40, 78, "7 trophies · ranked gold, silver or bronze by thresholds", 12, MUTED))
    colw = 1280 / 7
    for tier in TIER_NAME:
        st = "".join(f'<stop offset="{k / 4}" stop-color="{col}"/>' for k, col in enumerate(METAL[tier]))
        sl = c.smil('<animateTransform attributeName="gradientTransform" type="translate" from="0 0" to="68 0" dur="4s" repeatCount="indefinite"/>')
        c.define("m_" + tier, f'<linearGradient id="m_{tier}" gradientUnits="userSpaceOnUse" x1="-34" y1="0" x2="34" y2="0" spreadMethod="repeat">{st}{sl}</linearGradient>')
    c.define("spot", '<linearGradient id="spotg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFF3C4" stop-opacity=".30"/><stop offset="1" stop-color="#FFF3C4" stop-opacity="0"/></linearGradient>'
             '<linearGradient id="ped" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#1B1D21"/><stop offset=".5" stop-color="#32363D"/><stop offset="1" stop-color="#1B1D21"/></linearGradient>')
    for i, (lab, val, th) in enumerate(spec):
        cx = colw * i + colw / 2
        tier = sum(val >= t for t in th[1:])  # 0 bronze (floor), 1 silver, 2 gold
        nm = TIER_NAME[tier]
        m = f"url(#m_{nm})"
        c.add(f'<polygon class="spot" points="{n(cx - 10)},104 {n(cx + 10)},104 {n(cx + 70)},322 {n(cx - 70)},322" fill="url(#spotg)" style="animation-delay:{n(i * .4)}s"/>')
        # pedestal
        c.add(f'<ellipse cx="{n(cx)}" cy="336" rx="74" ry="14" fill="#000" opacity=".4"/>'
              f'<rect x="{n(cx - 58)}" y="296" width="116" height="40" fill="url(#ped)"/>'
              f'<ellipse cx="{n(cx)}" cy="336" rx="58" ry="11" fill="#1B1D21"/>'
              f'<ellipse cx="{n(cx)}" cy="296" rx="58" ry="11" fill="#3A3E46"/><ellipse cx="{n(cx)}" cy="295" rx="50" ry="8" fill="#2A2D33"/>')
        c.add(c.T(cx, 322, fmt(val), 20, TXT, 800, "b", anchor="middle"))
        # trophy (cup, stem, base) on cylindrical metal
        cup = "M-32 -86H32V-62C32 -34 17 -20 0 -20C-17 -20 -32 -34 -32 -62Z"
        hl = "M-32 -76H-46C-52 -76 -52 -50 -34 -46M32 -76H46C52 -76 52 -50 34 -46"
        t = [f'<ellipse cx="0" cy="2" rx="40" ry="6" fill="#000" opacity=".35"/>',
             f'<path d="{hl}" fill="none" stroke="{m}" stroke-width="6" stroke-linecap="round"/>',
             f'<rect x="-6" y="-22" width="12" height="28" fill="{m}"/>',
             f'<path d="M-24 4H24L20 -6H-20Z" fill="{m}"/>',
             f'<rect x="-30" y="2" width="60" height="9" rx="3" fill="{m}"/>',
             f'<path d="{cup}" fill="{m}"/><ellipse cx="0" cy="-86" rx="32" ry="6" fill="{METAL[nm][2]}" opacity=".9"/>',
             f'<path d="M-24 -82C-26 -62 -14 -32 0 -28" fill="none" stroke="#fff" stroke-opacity=".28" stroke-width="3" stroke-linecap="round"/>']
        eng = str(3 - tier)
        t.append(c.T(0.8, -43.2, "#" + eng, 22, "#FFFFFF", 800, "b", anchor="middle", extra=' opacity=".45"'))
        t.append(c.T(0, -44, "#" + eng, 22, "#2B1A05", 800, "b", anchor="middle", extra=' opacity=".75"'))
        c.add(f'<g transform="translate({n(cx)} 290)"><g class="tf" style="animation-delay:{n(i * .35)}s">{"".join(t)}</g></g>')
        # labels + progress
        c.add(c.T(cx, 372, lab, 17, TXT, 700, "b", anchor="middle"))
        nxt = th[tier + 1] if tier < 2 else None
        f = 1.0 if nxt is None else min(1, val / nxt)
        c.add(f'<rect x="{n(cx - 52)}" y="388" width="104" height="6" rx="3" fill="#1F2226"/>'
              f'<rect class="bar" x="{n(cx - 52)}" y="388" width="{n(104 * f)}" height="6" rx="3" fill="{METAL[nm][2]}" style="animation-delay:{n(i * .12)}s"/>')
        c.add(c.M(cx, 416, f"{nm} · max tier" if nxt is None else f"{nm} · {val}/{nxt} to {TIER_NAME[tier + 1]}", 11, MUTED, anchor="middle"))
    c.style(".tf{animation:tfl 4.2s ease-in-out infinite}" + kf("tfl", [(0, "transform:translateY(0)"), (50, "transform:translateY(-5px)"), (100, "transform:translateY(0)")]) +
            ".spot{animation:spot 5s ease-in-out infinite}" + kf("spot", [(0, "opacity:.55"), (50, "opacity:1"), (100, "opacity:.55")]) +
            ".bar{animation:bar 9s infinite;transform-box:fill-box;transform-origin:left}" + kf("bar", [(0, "transform:scaleX(0)"), (12, "transform:scaleX(1)"), (92, "transform:scaleX(1)"), (97, "transform:scaleX(0)"), (100, "transform:scaleX(0)")]))
    return c


# ───────────────────────────── 9 · github achievements ─────────────────────────────
def glyph(name, col):
    """original, hand-drawn 40x40 glyphs (stroke style), centred on 0,0"""
    s = f'fill="none" stroke="{col}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"'
    k = name.lower()
    if "shark" in k:
        return f'<path {s} d="M-16 10C-8 8-6 -2-2 -16C6 -8 14 0 16 10Z"/><path {s} d="M-18 16Q-12 12-6 16T6 16T18 16"/>'
    if "yolo" in k:
        return f'<path {s} d="M0 -16V4"/><circle cx="0" cy="13" r="1.5" fill="{col}" stroke="{col}"/><path {s} d="M-14 -10l-6 -4M14 -10l6 -4"/>'
    if "quickdraw" in k:
        return f'<path {s} d="M4 -18L-10 3H0L-4 18L10 -3H0Z"/>'
    if "star" in k:
        pts = " ".join(f"{n((17 if j % 2 == 0 else 7) * math.sin(j * math.pi / 5))},{n(-(17 if j % 2 == 0 else 7) * math.cos(j * math.pi / 5))}" for j in range(10))
        return f'<polygon {s} points="{pts}"/>'
    if "galaxy" in k:
        return f'<path {s} d="M0 0C0 -4 6 -4 6 0C6 8-6 8-8 -2C-10 -12 4 -16 12 -8"/>'
    if "pair" in k:
        return f'<circle {s} cx="-7" cy="0" r="10"/><circle {s} cx="7" cy="0" r="10"/>'
    if "arctic" in k or "vault" in k:
        return "".join(f'<path {s} d="M0 -17V17" transform="rotate({a})"/>' for a in (0, 60, 120)) + f'<circle cx="0" cy="0" r="3" fill="{col}"/>'
    if "sponsor" in k or "heart" in k:
        return f'<path {s} d="M0 14C-18 2-14 -14 -5 -12C-2 -11 0 -8 0 -8C0 -8 2 -11 5 -12C14 -14 18 2 0 14Z"/>'
    if "source" in k or "sourcerer" in k:
        return f'<circle {s} cx="-8" cy="-12" r="4"/><circle {s} cx="-8" cy="12" r="4"/><circle {s} cx="10" cy="-2" r="4"/><path {s} d="M-8 -8V8M-8 4C-8 -2 4 2 6 -2"/>'
    if "mars" in k:
        return f'<circle {s} cx="0" cy="0" r="13"/><path {s} d="M-12 -4Q0 2 12 -4M-9 7Q0 11 9 7"/>'
    return f'<path {s} d="M0 -17L4 -5L17 -4L7 4L10 17L0 10L-10 17L-7 4L-17 -4L-4 -5Z"/>'


@card
def achievements(D):
    ach = D["achievements"][:12]
    nn = len(ach)
    per = min(nn, 6)
    rows = math.ceil(nn / per)
    H = 120 + rows * 200 + 20
    c = Card("09-achievements", 1280, H, "GitHub achievements", sample=D["sample"] or D.get("ach_sample", False))
    c.add(c.T(40, 54, "GitHub Achievements", 26, TXT, 800, "b") + c.M(40, 78, f"{nn} badges earned · tiers from your profile", 12, MUTED))
    accents = [TANG, BUTTER, SAGE, BLUSH]
    colw = 1200 / per
    R = 54
    hexp = " ".join(f"{n(R * math.cos(math.radians(60 * k - 90)))},{n(R * math.sin(math.radians(60 * k - 90)))}" for k in range(6))
    hexi = " ".join(f"{n((R - 8) * math.cos(math.radians(60 * k - 90)))},{n((R - 8) * math.sin(math.radians(60 * k - 90)))}" for k in range(6))
    css = ".hx{transform-box:fill-box;transform-origin:center}"
    for i, (nm, tier) in enumerate(ach):
        r, ci = divmod(i, per)
        inrow = per if (r + 1) * per <= nn else nn - r * per
        cx = 40 + colw * (ci + .5) + (per - inrow) * colw / 2
        cy = 168 + r * 200
        col = accents[i % 4]
        flip = 28 + (i * 9) % 50
        css += (f".h{i}{{animation:h{i} 16s infinite}}" + kf(f"h{i}", [
            (0, "transform:rotate(-200deg) scale(0);opacity:0"), (6 + i * .8, "transform:rotate(-200deg) scale(0);opacity:0;animation-timing-function:cubic-bezier(.2,1.2,.4,1)"),
            (14 + i * .8, "transform:none;opacity:1"), (flip, "transform:scaleX(1)"), (flip + 2.5, "transform:scaleX(0)"), (flip + 5, "transform:scaleX(1)"),
            (100, "transform:scaleX(1)")]))
        chip = ""
        if tier > 1:
            chip = (f'<g transform="translate(40 -40)"><rect x="-17" y="-12" width="34" height="24" rx="12" fill="{col}" stroke="{BG}" stroke-width="3"/>'
                    f'{c.T(0, 5, f"x{tier}", 14, INK, 800, "b", anchor="middle")}</g>')
        c.add(f'<g transform="translate({n(cx)} {n(cy)})"><g class="hx h{i}"><polygon points="{hexp}" fill="#17191C" stroke="{col}" stroke-width="2.5" stroke-linejoin="round"/>'
              f'<polygon points="{hexi}" fill="none" stroke="{col}" stroke-opacity=".25" stroke-width="1.5" stroke-linejoin="round"/>{glyph(nm, col)}{chip}</g>'
              f'{c.T(0, 96, nm, 17, TXT, 700, "b", anchor="middle")}</g>')
    c.style(css)
    return c


# ───────────────────────────── 10 · competitive programming ─────────────────────────────
@card
def competitive(D):
    c = Card("10-competitive", 1280, 350, "Competitive programming profiles")
    c.add(c.T(40, 54, "Competitive Programming", 26, TXT, 800, "b") + c.M(40, 78, "problems solved across the four big judges (SAMPLE counts, edit in render.py)", 12, MUTED))
    keys = ["tangerine", "blush", "sage", "butter"]
    cw, ch, gap = 290, 226, 20
    x0, y0 = 30, 96
    c.define("shg", '<linearGradient id="shg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
    css = ""
    for i, (lab, slug, unit, num, prog, url) in enumerate(CFG["platforms"]):
        x = x0 + i * (cw + gap)
        col = SOLID[keys[i % 4]]
        c.define(f"cp{i}", f'<clipPath id="cp{i}"><rect x="{x}" y="{y0}" width="{cw}" height="{ch}" rx="20"/></clipPath>')
        g = [f'<rect x="{x}" y="{y0}" width="{cw}" height="{ch}" rx="20" fill="{col}"/>',
             f'<g clip-path="url(#cp{i})"><path transform="translate({x + cw - 150} {y0 + ch - 150}) scale(8.4)" d="{ICONS[slug]}" fill="{INK}" opacity=".12"/>'
             f'<rect class="sh" x="{x - 120}" y="{y0 - 20}" width="90" height="{ch + 40}" fill="url(#shg)" transform="skewX(-18)" style="animation-delay:{i * .5}s"/></g>',
             c.icon(slug, x + 24, y0 + 24, 30, INK),
             c.T(x + 64, y0 + 47, lab, 22, INK, 800, "b"),
             c.T(x + 24, y0 + 134, fmt(num), 64, INK, 800, "b", ls=-1),
             c.M(x + 26, y0 + 160, unit, 13, INK, extra=' opacity=".75"'),
             f'<rect x="{x + 24}" y="{y0 + ch - 36}" width="{cw - 48}" height="8" rx="4" fill="{INK}" opacity=".15"/>',
             f'<rect class="pb" x="{x + 24}" y="{y0 + ch - 36}" width="{n((cw - 48) * prog)}" height="8" rx="4" fill="{INK}" style="animation-delay:{i * .15}s"/>']
        c.add(f'<g class="fl" style="animation-delay:{n(i * .6)}s">{"".join(g)}</g>')
    c.style(".fl{animation:fl 5s ease-in-out infinite}" + kf("fl", [(0, "transform:translateY(0)"), (50, "transform:translateY(-5px)"), (100, "transform:translateY(0)")]) +
            ".sh{animation:sh 6s infinite}" + kf("sh", [(0, "transform:translateX(0) skewX(-18deg)"), (45, "transform:translateX(0) skewX(-18deg)"), (75, "transform:translateX(560px) skewX(-18deg)"), (100, "transform:translateX(560px) skewX(-18deg)")]) +
            ".pb{animation:pb 8s infinite;transform-box:fill-box;transform-origin:left}" + kf("pb", [(0, "transform:scaleX(0)"), (15, "transform:scaleX(1)"), (92, "transform:scaleX(1)"), (97, "transform:scaleX(0)"), (100, "transform:scaleX(0)")]))
    return c


# ───────────────────────────── 11 · project cards ─────────────────────────────
LANG_DOT = {"TypeScript": "#3178C6", "JavaScript": "#F7DF1E", "Python": "#3572A5", "HTML": "#E34C26", "Java": "#B07219", "C++": "#F34B7D"}


@card
def projects(D):
    out = []
    for i, (name, desc, lang, techs, ck) in enumerate(CFG["projects"]):
        col = SOLID[ck]
        c = Card(f"11-project-{i + 1}", 630, 234, f"Project {name}", sample=False, bg=False)
        c.define("cl", f'<clipPath id="pc"><rect x="1" y="1" width="628" height="224" rx="20"/></clipPath>')
        c.define("shg", '<linearGradient id="shg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>')
        c.add(f'<g class="fl" style="animation-delay:{i * .5}s"><rect x="1" y="1" width="628" height="224" rx="20" fill="{col}"/>'
              f'<g clip-path="url(#pc)"><rect class="sh" x="-140" y="-10" width="100" height="250" fill="url(#shg)" transform="skewX(-18)" style="animation-delay:{i * .7}s"/></g>')
        book = "M2 3.5h5.5A2.5 2.5 0 0 1 10 6v10.5A2.5 2.5 0 0 0 7.5 14H2zM18 3.5h-5.5A2.5 2.5 0 0 0 10 6v10.5a2.5 2.5 0 0 1 2.5-2.5H18z"
        c.add(f'<g transform="translate(28 30) scale(1.2)"><path d="{book}" fill="none" stroke="{INK}" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round"/></g>')
        nsz = min(24, 440 / W(name, 1, 800))
        c.add(c.T(62, 52, name, nsz, INK, 800, "b"))
        cw_ = W("Public", 12, 400, "m") + 22
        c.add(f'<rect x="{630 - 28 - cw_}" y="30" width="{n(cw_)}" height="24" rx="12" fill="none" stroke="{INK}" stroke-opacity=".6"/>' + c.M(630 - 28 - cw_ / 2, 46, "Public", 12, INK, anchor="middle"))
        for li, ln in enumerate(wrap(desc, 17, 574, 500)[:2]):
            c.add(c.T(28, 98 + li * 26, ln, 17, INK, 500, "b", extra=' opacity=".88"'))
        # language pill
        lw = W(lang, 13, 400, "m") + 40
        c.add(f'<rect x="28" y="162" width="{n(lw)}" height="36" rx="18" fill="{INK}" opacity=".9"/><circle cx="48" cy="180" r="6" fill="{LANG_DOT.get(lang, col)}"/>' + c.M(62, 185, lang, 13, "#F3EEE6"))
        x = 28 + lw + 12
        for t in techs[:5]:
            c.add(f'<g transform="translate({n(x + 18)} 180)"><circle r="18" fill="{INK}" opacity=".9"/>{c.icon(t, -9, -9, 18, "#F3EEE6")}</g>')
            x += 44
        c.add("</g>")
        c.style(".fl{animation:fl 5s ease-in-out infinite}" + kf("fl", [(0, "transform:translateY(0)"), (50, "transform:translateY(5px)"), (100, "transform:translateY(0)")]) +
                ".sh{animation:sh 6s infinite}" + kf("sh", [(0, "transform:translateX(0) skewX(-18deg)"), (45, "transform:translateX(0) skewX(-18deg)"), (80, "transform:translateX(900px) skewX(-18deg)"), (100, "transform:translateX(900px) skewX(-18deg)")]))
        out.append(c)
    return out


# ───────────────────────────── 12 · link buttons + footer ─────────────────────────────
@card
def buttons(D):
    out = []
    for i, (lab, slug, url) in enumerate(CFG["links"]):
        c = Card(f"12-link-{i + 1}-{lab.lower()}", 168, 76, f"{lab} link button", bg=False)
        b = brand(slug) if slug not in ("github",) else TXT
        h = b.lstrip("#")
        if 0.2126 * int(h[0:2], 16) + 0.7152 * int(h[2:4], 16) + 0.0722 * int(h[4:6], 16) < 90:
            b = TXT
        c.define("ug", '<linearGradient id="ug" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#FF8A3D" stop-opacity="0"/><stop offset=".3" stop-color="#FF8A3D"/><stop offset=".7" stop-color="#FFD45C"/>'
                 '<stop offset="1" stop-color="#FFD45C" stop-opacity="0"/></linearGradient><filter id="glow" x="-30%" y="-300%" width="160%" height="700%"><feGaussianBlur stdDeviation="3.5"/></filter>')
        tw = W(lab, 15, 700)
        tot = 26 + 10 + tw
        sx = (168 - tot) / 2
        c.add(f'<g class="btn" style="animation-delay:{i * .2}s"><rect x="2" y="2" width="164" height="60" rx="16" fill="#15171A" stroke="{BORDER}"/>'
              f'{c.icon(slug, sx, 18, 26, b)}{c.T(sx + 36, 38.5, lab, 15, TXT, 700, "b")}'
              f'<g class="ul"><rect x="24" y="50" width="120" height="3" rx="1.5" fill="url(#ug)" filter="url(#glow)"/><rect x="24" y="50" width="120" height="3" rx="1.5" fill="url(#ug)"/></g></g>')
        c.style(".btn{animation:btn 5s ease-in-out infinite}" + kf("btn", [(0, "transform:translateY(0)"), (50, "transform:translateY(-3px)"), (100, "transform:translateY(0)")]) +
                ".ul{animation:ul 3s ease-in-out infinite}" + kf("ul", [(0, "opacity:.45"), (50, "opacity:1"), (100, "opacity:.45")]))
        out.append(c)
    return out


@card
def footer(D):
    msg = "Thanks for stopping by - let's build something that scales."
    size = 21
    c = Card("13-footer", 1280, 96, msg)
    wt = W(msg, size, 400, "m")
    pw = W("> ", size, 400, "m")
    px = (1280 - wt - pw) / 2
    x, y, N = px + pw, 56, len(msg)
    adv = W("m", size, 400, "m")
    c.define("fclip", f'<clipPath id="fclip"><rect class="fcl" x="{n(x - 2)}" y="{y - 26}" width="{n(wt + 6)}" height="40"/></clipPath>')
    c.add(c.M(px, y, ">", size, SAGE) + f'<g clip-path="url(#fclip)">{c.M(x, y, msg, size, TXT)}</g>')
    blink = c.smil('<animate attributeName="opacity" values="1;0;1" dur="1s" repeatCount="indefinite" calcMode="discrete"/>')
    c.add(f'<g class="fcu" style="transform:translateX({n(wt)}px)"><rect x="{n(x + 1)}" y="{y - 20}" width="{n(adv - 3)}" height="26" fill="{TANG}">{blink}</rect></g>')
    t = [(0, "transform:scaleX(0)"), (5, f"transform:scaleX(0);animation-timing-function:steps({N},end)"), (50, "transform:scaleX(1)"), (92, "transform:scaleX(1)"), (95, "transform:scaleX(0)"), (100, "transform:scaleX(0)")]
    u = [(0, "transform:translateX(0)"), (5, f"transform:translateX(0);animation-timing-function:steps({N},end)"), (50, f"transform:translateX({n(wt)}px)"), (92, f"transform:translateX({n(wt)}px)"), (95, "transform:translateX(0)"), (100, "transform:translateX(0)")]
    c.style(".fcl{animation:fcl 10s infinite;transform-box:fill-box;transform-origin:left}.fcu{animation:fcu 10s infinite}" + kf("fcl", t) + kf("fcu", u))
    return c


def main():
    OUT.mkdir(exist_ok=True)
    D = load()
    only = os.environ.get("ONLY")
    for fn in CARDS:
        cards = fn(D)
        for cd in (cards if isinstance(cards, list) else [cards]):
            if only and only not in cd.name:
                continue
            svg = cd.render()
            (OUT / f"{cd.name}.svg").write_text(svg, encoding="utf8")
            print(f"{cd.name}.svg  {len(svg) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
