"""
Builds the SVG images for the GitHub profile README in the style of https://armin-rkb.github.io

    python tools/build_svgs.py [path/to/armin.webp]

Writes banner.svg, experience.svg, projects.svg, about.svg, skills.svg and contact.svg next to README.md.
Fonts (Space Grotesk, JetBrains Mono, SIL Open Font License) are downloaded to tools/.cache once and
embedded per image as a subset of only the letters that image uses, so the SVGs look the same everywhere.
Needs: pip install fonttools brotli
"""
import base64, io, math, os, random, sys, urllib.request
from xml.sax.saxutils import escape
from fontTools.ttLib import TTFont
from fontTools import subset

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(HERE, ".cache")
FONT_URLS = {
    ("jb", 400): "https://fonts.gstatic.com/s/jetbrainsmono/v24/tDbY2o-flEEny0FZhsfKu5WU4zr3E_BX0PnT8RD8yKxjPQ.ttf",
    ("jb", 600): "https://fonts.gstatic.com/s/jetbrainsmono/v24/tDbY2o-flEEny0FZhsfKu5WU4zr3E_BX0PnT8RD8FqtjPQ.ttf",
    ("sg", 400): "https://fonts.gstatic.com/s/spacegrotesk/v22/V8mQoQDjQSkFtoMM3T6r8E7mF71Q-gOoraIAEj7oUUsj.ttf",
    ("sg", 600): "https://fonts.gstatic.com/s/spacegrotesk/v22/V8mQoQDjQSkFtoMM3T6r8E7mF71Q-gOoraIAEj42Vksj.ttf",
    ("sg", 700): "https://fonts.gstatic.com/s/spacegrotesk/v22/V8mQoQDjQSkFtoMM3T6r8E7mF71Q-gOoraIAEj4PVksj.ttf",
}
FAMILY = {"sg": "Space Grotesk", "jb": "JetBrains Mono"}

# the portfolio palette
BG, BG2, CARD, LINE = "#07060d", "#0f0d1a", "#14111f", "#2a2540"
TEXT, MUTED, SOFT = "#ece9f6", "#9a94b3", "#c9c4dc"
MINT, PINK, AMBER, BLUE, LILAC = "#7ef2c4", "#ff8fc8", "#ffb35c", "#6fa8ff", "#b18cff"
PK, MT, GR, CR, AQ, OR, YL, BL = "#f6bfd2", "#b5e6c0", "#3fae5a", "#f4e1c6", "#9fe0d0", "#d9804a", "#f5b52e", "#4f86c6"
INK, INK2, PAPER = "#1f1630", "#463b5c", "#faeee0"
RAINBOW = [(0, MINT), (.45, BLUE), (.75, PINK), (1, AMBER)]


def font_path(fam, wt):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, f"{fam}{wt}.ttf")
    if not os.path.exists(p):
        urllib.request.urlretrieve(FONT_URLS[(fam, wt)], p)
    return p


_fonts = {}
def font(fam, wt):
    if (fam, wt) not in _fonts:
        _fonts[(fam, wt)] = TTFont(font_path(fam, wt))
    return _fonts[(fam, wt)]


def text_width(s, fam, wt, size, spacing=0.0):
    f = font(fam, wt)
    cmap, hmtx, upm = f.getBestCmap(), f["hmtx"], f["head"].unitsPerEm
    w = 0
    for ch in s:
        g = cmap.get(ord(ch)) or cmap.get(ord("?"))
        w += hmtx[g][0]
    return w * size / upm + spacing * max(0, len(s) - 1)


def wrap(s, fam, wt, size, maxw):
    lines, cur = [], ""
    for word in s.split(" "):
        test = (cur + " " + word).strip()
        if cur and text_width(test, fam, wt, size) > maxw:
            lines.append(cur)
            cur = word
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


class SVG:
    def __init__(self, w, h, title):
        self.w, self.h, self.title = w, h, title
        self.defs, self.css, self.body = [], [], []
        self.used = {}

    def use(self, fam, wt, s):
        self.used.setdefault((fam, wt), set()).update(s)

    def text(self, x, y, s, fam="sg", wt=400, size=16, fill=TEXT, anchor="start", spacing=0, extra=""):
        self.use(fam, wt, s)
        ls = f' letter-spacing="{spacing}"' if spacing else ""
        self.body.append(f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FAMILY[fam]}" font-weight="{wt}" font-size="{size}" '
                         f'fill="{fill}" text-anchor="{anchor}"{ls} {extra}>{escape(s)}</text>')

    def raw(self, s):
        self.body.append(s)

    def font_faces(self):
        out = []
        for (fam, wt), chars in sorted(self.used.items()):
            chars = set(chars) | {" "}
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = ["kern", "liga"]
            opts.name_IDs = []
            opts.notdef_outline = True
            f = TTFont(font_path(fam, wt))
            sub = subset.Subsetter(opts)
            sub.populate(text="".join(chars))
            sub.subset(f)
            buf = io.BytesIO()
            f.flavor = "woff2"
            f.save(buf)
            b64 = base64.b64encode(buf.getvalue()).decode()
            out.append(f"@font-face{{font-family:'{FAMILY[fam]}';font-weight:{wt};src:url(data:font/woff2;base64,{b64}) format('woff2');}}")
        return "".join(out)

    def save(self, name):
        style = self.font_faces() + "".join(self.css)
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.title)}"><title>{escape(self.title)}</title>'
               f'<style>{style}</style><defs>{"".join(self.defs)}</defs>{"".join(self.body)}</svg>')
        with open(os.path.join(ROOT, name), "w", encoding="utf-8") as fh:
            fh.write(svg)
        print(f"{name}: {len(svg) // 1024} KB")


def lin_grad(gid, stops, x1, x2, y1=0, y2=0, units="userSpaceOnUse"):
    st = "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in stops)
    return f'<linearGradient id="{gid}" gradientUnits="{units}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{st}</linearGradient>'


def wave_path(x0, width, mid, amp_max, lam, phase, step=2.0, boost=0.0):
    pts = []
    n = int(width / step)
    for i in range(n + 1):
        x = i * step
        t = x / width
        amp = amp_max * t ** 1.8 + boost
        pts.append(f"{x0 + x:.1f},{mid + amp * math.sin(2 * math.pi * x / lam - phase):.2f}")
    return "M" + " L".join(pts)


def card(svg, fill=BG, rx=22):
    svg.defs.append(f'<clipPath id="card"><rect width="{svg.w}" height="{svg.h}" rx="{rx}"/></clipPath>')
    svg.raw(f'<rect width="{svg.w}" height="{svg.h}" rx="{rx}" fill="{fill}"/>')


def bigword(svg, s, x, y, size, color, opacity):
    svg.use("sg", 700, s)
    svg.raw(f'<g clip-path="url(#card)"><text x="{x}" y="{y}" font-family="Space Grotesk" font-weight="700" font-size="{size}" '
            f'letter-spacing="{-size * .04:.1f}" fill="none" stroke="{color}" stroke-opacity="{opacity}" stroke-width="1.5">{escape(s)}</text></g>')


def section_head(svg, x, kicker, title, kicker_color=MINT, title_color=TEXT, y=64):
    svg.text(x, y, kicker, "jb", 400, 15, kicker_color)
    svg.text(x, y + 48, title, "sg", 700, 42, title_color, spacing=-1.3)


# --------------------------------------------------------------------------------------------- banner
def banner():
    s = SVG(1000, 392, "Armin Karimi Birgani, creative developer building games, VR, playful things and tools with AI")
    card(s)
    rnd = random.Random(7)
    # stars
    stars = []
    for i in range(150):
        x, y, r = rnd.uniform(0, 1000), rnd.uniform(0, 340), rnd.uniform(.5, 1.6)
        c = TEXT if rnd.random() < .82 else rnd.choice([MINT, PINK, AMBER, BLUE])
        cls = ' class="tw"' if rnd.random() < .3 else ""
        delay = f' style="animation-delay:{rnd.uniform(0, 4):.2f}s"' if cls else ""
        stars.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="{c}" opacity="{rnd.uniform(.35, .9):.2f}"{cls}{delay}/>')
    s.css.append(".tw{animation:tw 3.2s ease-in-out infinite}@keyframes tw{50%{opacity:.08}}")
    s.raw('<g clip-path="url(#card)">' + "".join(stars) + "</g>")
    # planet horizon
    s.defs.append('<filter id="glow" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="9"/></filter>')
    s.defs.append('<radialGradient id="atmo" cx="50%" cy="0%" r="60%"><stop offset="0" stop-color="#6fa8ff" stop-opacity=".28"/>'
                  '<stop offset="1" stop-color="#6fa8ff" stop-opacity="0"/></radialGradient>')
    top, r = 350, 1500
    cy = top + r
    s.raw(f'<g clip-path="url(#card)"><ellipse cx="500" cy="{top}" rx="620" ry="90" fill="url(#atmo)"/>'
          f'<circle cx="500" cy="{cy}" r="{r}" fill="none" stroke="{BLUE}" stroke-width="16" opacity=".35" filter="url(#glow)"/>'
          f'<circle cx="500" cy="{cy}" r="{r}" fill="#0b0a14" stroke="{MINT}" stroke-width="1.6" stroke-opacity=".7"/>'
          f'<circle cx="500" cy="{cy + 14}" r="{r}" fill="none" stroke="{PINK}" stroke-width="10" opacity=".12" filter="url(#glow)"/></g>')
    # eyebrow
    x0 = 58
    s.text(x0, 72, "// player one has entered the game", "jb", 400, 15, MINT)
    # name: Armin stays light, the colour starts gradually inside Karimi
    size, sp = 78, -3.1
    first, rest = "Armin ", "Karimi Birgani"
    w_first = text_width(first, "sg", 700, size, sp) + sp
    w_rest = text_width(rest, "sg", 700, size, sp)
    xk, xe = x0 + w_first, x0 + w_first + w_rest
    s.defs.append(lin_grad("name", [(0, TEXT), (.12, "#bfeedd"), (.32, MINT), (.58, BLUE), (.8, PINK), (1, AMBER)], xk, xe))
    s.use("sg", 700, first + rest)
    s.raw(f'<text x="{x0}" y="152" font-family="Space Grotesk" font-weight="700" font-size="{size}" letter-spacing="{sp}" fill="{TEXT}">'
          f'{escape(first)}<tspan fill="url(#name)">{escape(rest)}</tspan></text>')
    # the wavy rainbow underline: draws in, then flows
    name_w = xe - x0
    s.defs.append(lin_grad("wave", RAINBOW, x0, xe))
    frames = [wave_path(x0, name_w, 182, 11, 34, 2 * math.pi * k / 12, step=3.4) for k in range(13)]
    s.defs.append(f'<clipPath id="draw"><rect x="{x0 - 6}" y="150" width="0" height="70"><animate attributeName="width" '
                  f'from="0" to="{name_w + 14:.0f}" begin=".4s" dur="1.6s" fill="freeze" calcMode="spline" keySplines=".2 .8 .2 1" keyTimes="0;1"/></rect></clipPath>')
    s.raw(f'<path clip-path="url(#draw)" d="{frames[0]}" fill="none" stroke="url(#wave)" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">'
          f'<animate attributeName="d" dur="2s" repeatCount="indefinite" values="{";".join(frames)}"/></path>')
    # role line with cycling roles and a blinking caret
    prefix = "Creative developer building "
    s.text(x0, 232, prefix, "sg", 400, 24, MUTED)
    xr = x0 + text_width(prefix, "sg", 400, 24)
    roles = ["games people love.", "VR worlds in Unreal.", "playful things for kids.", "tools with AI in the loop.", "ideas into prototypes."]
    n = len(roles)
    span = 100 / n
    s.css.append(f".role{{opacity:0;animation:role {n * 2.8}s infinite}}"
                 f"@keyframes role{{0%{{opacity:0;transform:translateY(8px)}}1.5%{{opacity:1;transform:none}}{span - 1.5:.1f}%{{opacity:1;transform:none}}"
                 f"{span:.1f}%{{opacity:0;transform:translateY(-6px)}}100%{{opacity:0}}}}"
                 ".caret{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}")
    for i, role in enumerate(roles):
        s.use("sg", 600, role)
        s.use("jb", 600, "_")
        s.raw(f'<text class="role" style="animation-delay:{i * 2.8}s" x="{xr:.1f}" y="232" font-family="Space Grotesk" font-weight="600" '
              f'font-size="24" fill="{TEXT}">{escape(role)}<tspan class="caret" font-family="JetBrains Mono" fill="{MINT}">_</tspan></text>')
    # stats, as on the site
    for i, (num, label, col) in enumerate([("14", "projects on show", MINT), ("7", "companies worked at", PINK), ("2", "engines, plus custom C++", AMBER)]):
        x = x0 + i * 210
        s.text(x, 296, num, "sg", 700, 40, col, spacing=-1)
        s.text(x, 318, label, "sg", 400, 14, MUTED)
    s.save("banner.svg")


# --------------------------------------------------------------------------------------------- experience
JOBS = [
    ("NewCompliance", "Technical Application Specialist · 09/2025 – now",
     "Configuring ACTiQ, a hospital platform that links systems via HL7 FHIR, and helping care teams by phone."),
    ("Hulan", "Full Stack Developer · 02/2025 – 08/2025",
     "Designed, led and built Paint Splatters for Pillo Play; gamified reading tasks for dyslexic kids in React."),
    ("Paladin Studios", "Gameplay Programmer · 11/2022 – 04/2024",
     "Cut the Rope 3 for Apple Arcade and Vision Pro, from prototype to post-release, and Wayward Shoals."),
    ("Vertigo Studios Amsterdam", "VR Programmer · Internship · 2022",
     "Sense of weight and a designer tool for enemy spawn points in Metro Awakening VR (Unreal Engine 5)."),
    ("Cyborn", "VR Gameplay Programmer · Internship",
     "Interactable props, VR puzzles, mechanics and a core level for Hubris."),
    ("Azerion & GamePoint", "Game Developer · 2017 – 2018",
     "HTML5 games and Flash ports, casino game prototypes in Unity and a Facebook Instant game."),
    ("Breda University of Applied Sciences", "Creative Media and Game Technologies · 2018 – 2022",
     "Team projects in Unity, Unreal and two custom C++ engines, all run with Scrum."),
]


def experience():
    step, top = 94, 168
    h = top + step * len(JOBS) + 6
    s = SVG(1000, h, "Experience: " + "; ".join(f"{c}, {r}" for c, r, _ in JOBS))
    card(s)
    bigword(s, "EXPERIENCE", 300, 128, 150, TEXT, .07)
    section_head(s, 58, "01 — Experience", "Where I’ve worked")
    lx = 76
    s.defs.append(lin_grad("tl", [(0, MINT), (.25, BLUE), (.5, PINK), (.75, AMBER), (1, LILAC)], 0, 0, top, top + step * (len(JOBS) - 1)))
    s.raw(f'<line x1="{lx}" y1="{top}" x2="{lx}" y2="{top + step * (len(JOBS) - 1)}" stroke="url(#tl)" stroke-width="2"/>')
    cols = [MINT, BLUE, PINK, AMBER, LILAC]
    s.css.append(".lvl{animation:pop .6s cubic-bezier(.3,1.8,.5,1) forwards;transform-box:fill-box;transform-origin:center}"
                 "@keyframes pop{from{transform:scale(.2);opacity:0}}"
                 ".row{animation:slide .8s cubic-bezier(.2,.8,.2,1) forwards}@keyframes slide{from{transform:translateX(-24px);opacity:0}}"
                 ".pulse{animation:pulse 1.4s ease-in-out infinite;transform-box:fill-box;transform-origin:center}@keyframes pulse{50%{opacity:.25;transform:scale(.7)}}")
    for i, (co, role, desc) in enumerate(JOBS):
        y = top + i * step
        c = cols[i % len(cols)]
        num = str(len(JOBS) - i)
        delay = f"animation-delay:{.15 + i * .12:.2f}s"
        s.use("jb", 600, num)
        if i == 0:
            s.raw(f'<g class="lvl" style="{delay}"><circle cx="{lx}" cy="{y}" r="22" fill="{MINT}" opacity=".18"/>'
                  f'<circle cx="{lx}" cy="{y}" r="16" fill="{MINT}"/>'
                  f'<text x="{lx}" y="{y + 4.5}" text-anchor="middle" font-family="JetBrains Mono" font-weight="600" font-size="13" fill="{BG}">{num}</text></g>')
        else:
            s.raw(f'<g class="lvl" style="{delay}"><circle cx="{lx}" cy="{y}" r="16" fill="{BG}" stroke="{c}" stroke-width="2"/>'
                  f'<text x="{lx}" y="{y + 4.5}" text-anchor="middle" font-family="JetBrains Mono" font-weight="600" font-size="13" fill="{TEXT}">{num}</text></g>')
        tx = lx + 42
        s.raw(f'<g class="row" style="{delay}">')
        s.text(tx, y + 7, co, "sg", 600, 22, TEXT)
        if i == 0:
            px = tx + text_width(co, "sg", 600, 22) + 14
            label = "NOW PLAYING"
            pw = text_width(label, "jb", 600, 11, 0.8) + 32
            s.raw(f'<rect x="{px}" y="{y - 10}" width="{pw:.0f}" height="22" rx="11" fill="{MINT}"/>'
                  f'<circle class="pulse" cx="{px + 12}" cy="{y + 1}" r="3.5" fill="{BG}"/>')
            s.text(px + 21, y + 5, label, "jb", 600, 11, BG, spacing=.8)
        s.text(tx, y + 32, role, "jb", 400, 13, MUTED)
        if tx + text_width(desc, "sg", 400, 16) > 960:
            print(f"  warning: '{co}' description runs off the card")
        s.text(tx, y + 58, desc, "sg", 400, 16, SOFT)
        s.raw("</g>")
    s.save("experience.svg")


# --------------------------------------------------------------------------------------------- projects header
def projects_head():
    s = SVG(1000, 150, "Projects: things I’ve built")
    card(s)
    # drifting level-editor dot grid with a soft aurora, like the Projects section of the site
    s.defs.append(f'<pattern id="dots" width="30" height="30" patternUnits="userSpaceOnUse"><circle cx="15" cy="15" r="1.3" fill="{TEXT}" opacity=".16"/>'
                  '<animateTransform attributeName="patternTransform" type="translate" from="0 0" to="30 30" dur="6s" repeatCount="indefinite"/></pattern>')
    s.defs.append('<radialGradient id="au1"><stop offset="0" stop-color="#7ef2c4" stop-opacity=".18"/><stop offset="1" stop-color="#7ef2c4" stop-opacity="0"/></radialGradient>'
                  '<radialGradient id="au2"><stop offset="0" stop-color="#ff8fc8" stop-opacity=".16"/><stop offset="1" stop-color="#ff8fc8" stop-opacity="0"/></radialGradient>')
    s.css.append(".au{animation:au 9s ease-in-out infinite alternate}@keyframes au{to{transform:translate(60px,-14px)}}")
    s.raw('<g clip-path="url(#card)"><ellipse class="au" cx="760" cy="40" rx="320" ry="130" fill="url(#au1)"/>'
          '<ellipse class="au" style="animation-delay:-4s" cx="250" cy="150" rx="300" ry="110" fill="url(#au2)"/>'
          f'<rect width="1000" height="150" fill="url(#dots)"/></g>')
    bigword(s, "PROJECTS", 380, 126, 150, PINK, .12)
    section_head(s, 58, "02 — Projects", "Things I’ve built")
    s.save("projects.svg")


# --------------------------------------------------------------------------------------------- about
STICKERS = [("Developer", PK, -8, 38, 92), ("Game designer", MT, 6, 226, 70), ("Photographer", YL, -4, 262, 182),
            ("Makes clothes", AQ, 8, 18, 248), ("Music maker", BL, -6, 250, 318), ("AI builder", OR, 5, 28, 392), ("Gamer", GR, -3, 150, 440)]


def about(photo_path):
    W, H = 1000, 560
    s = SVG(W, H, "About: Howdy! I’m Armin, a creative developer and a man of many colors")
    card(s, PAPER)
    # drifting colour blobs from the photo's palette
    blobs = [(PK, 120, 60, 300), (MT, 900, 120, 330), (YL, 520, 330, 260), (AQ, 80, 520, 300), (OR, 930, 560, 260)]
    for i, (c, x, y, r) in enumerate(blobs):
        s.defs.append(f'<radialGradient id="b{i}"><stop offset="0" stop-color="{c}" stop-opacity=".7"/><stop offset="1" stop-color="{c}" stop-opacity="0"/></radialGradient>')
    s.css.append(".blob{animation:drift 14s ease-in-out infinite alternate}@keyframes drift{to{transform:translate(46px,-34px)}}")
    s.raw('<g clip-path="url(#card)">' + "".join(
        f'<circle class="blob" style="animation-delay:-{i * 3}s" cx="{x}" cy="{y}" r="{r}" fill="url(#b{i})"/>' for i, (c, x, y, r) in enumerate(blobs)) + "</g>")
    # photo with stacked colour offsets
    with open(photo_path, "rb") as fh:
        img = base64.b64encode(fh.read()).decode()
    px, py, pw, ph = 70, 60, 230, 288
    stack = "".join(f'<rect x="{px + k * 9}" y="{py + k * 9}" width="{pw}" height="{ph}" rx="18" fill="{c}"/>' for k, c in reversed(list(enumerate([MT, PK, YL, BL], 1))))
    s.defs.append(f'<clipPath id="ph"><rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="18"/></clipPath>')
    s.raw(f'<g transform="rotate(-2 {px + pw / 2} {py + ph / 2})">{stack}'
          f'<image clip-path="url(#ph)" x="{px}" y="{py}" width="{pw}" height="{ph}" preserveAspectRatio="xMidYMid slice" xlink:href="data:image/webp;base64,{img}"/>'
          f'<rect x="{px}" y="{py}" width="{pw}" height="{ph}" rx="18" fill="none" stroke="{INK}" stroke-width="3"/></g>')
    # stickers bobbing around the photo
    s.css.append(".st{animation:bob 5s ease-in-out infinite}@keyframes bob{50%{transform:translateY(-6px)}}")
    for i, (label, col, rot, x, y) in enumerate(STICKERS):
        w = text_width(label, "sg", 700, 14) + 28
        s.raw(f'<g class="st" style="animation-delay:-{i * .7:.1f}s"><g transform="rotate({rot} {x + w / 2} {y})">'
              f'<rect x="{x}" y="{y - 13 + 4}" width="{w:.0f}" height="28" rx="14" fill="{INK}"/>'
              f'<rect x="{x}" y="{y - 13}" width="{w:.0f}" height="28" rx="14" fill="{col}" stroke="{INK}" stroke-width="2"/>')
        s.text(x + 14, y + 6, label, "sg", 700, 14, INK)
        s.raw("</g></g>")
    # "a man of many colors", every letter its own colour
    tag_cols = ["#e0457b", "#1f9e62", "#e39b12", "#3b74c4", "#d4652a", "#8a5cd6", "#14a39a"]
    x, k = 60, 0
    s.use("sg", 700, "a man of many colors")
    spans = []
    for ch in "a man of many colors":
        if ch != " ":
            spans.append(f'<tspan fill="{tag_cols[k % len(tag_cols)]}">{ch}</tspan>')
            k += 1
        else:
            spans.append(" ")
    s.raw(f'<text x="64" y="{H - 62}" font-family="Space Grotesk" font-weight="700" font-size="30" letter-spacing="-.6">{"".join(spans)}</text>')
    for i, c in enumerate([PK, MT, GR, CR, AQ, OR, YL, BL]):
        s.raw(f'<circle cx="{78 + i * 32}" cy="{H - 30}" r="11" fill="{c}" stroke="#fff" stroke-width="3"/><circle cx="{78 + i * 32}" cy="{H - 30}" r="12.5" fill="none" stroke="{INK}" stroke-width="1.5"/>')
    # text column
    tx = 430
    s.text(tx, 84, "03 — About", "jb", 400, 15, "#0d7f55")
    s.text(tx, 134, "Howdy! I’m Armin.", "sg", 700, 44, INK, spacing=-1.4)
    paras = [
        "I’m a creative developer: I build games, VR and interactive play, and I like using whatever mix of code, design and tools fits the idea.",
        "I’ve shipped work at Paladin Studios, Vertigo Studios and Cyborn, designed and led a game for people with disabilities at Hulan, and today I’m a Technical Application Specialist at NewCompliance.",
        "A lot of my building happens with AI in the loop: Claude Code is my daily development partner, while I keep the design calls and the quality bar.",
    ]
    y = 186
    for p in paras:
        for line in wrap(p, "sg", 400, 17, 520):
            s.text(tx, y, line, "sg", 400, 17, INK2)
            y += 27
        y += 14
    s.save("about.svg")


# --------------------------------------------------------------------------------------------- skills
SKILL_ROWS = [
    [("Languages", PK, ["C++", "C#", "TypeScript", "JavaScript"]), ("Engines & frameworks", MT, ["Unity", "Unreal Engine", "React", "Phaser", "SFML"])],
    [("Design", YL, ["Game design", "Level design", "Quest & narrative design", "UX/UI design", "Accessible & inclusive design", "Serious games",
                     "Alternative controllers", "Game feel", "Playtesting & iteration", "Prototyping", "Wireframing", "Storyboarding", "Gamification"])],
    [("AI-assisted development", "#a9c8ef", ["Claude Code", "Multi-agent workflows", "Prompt & context engineering", "AI-assisted testing & code review", "Build & release automation"])],
    [("Creative", "#f4b48b", ["Photography", "Video editing", "Clothing design", "Music", "Drawing"]), ("Source control", AQ, ["Git", "Perforce", "Fork", "Sourcetree", "TortoiseSVN"])],
]


def balanced_lines(items, maxw, gap):
    """Fewest lines that fit, with the widest line as narrow as possible (so no lonely chip on the last line)."""
    n = len(items)
    width = lambda a, b: sum(w for _, w in items[a:b]) + gap * (b - a - 1)
    for k in range(1, n + 1):
        best = {}
        def solve(i, lines_left):
            if i == n:
                return (0, []) if lines_left == 0 else None
            if lines_left == 0:
                return None
            key = (i, lines_left)
            if key in best:
                return best[key]
            res = None
            for j in range(i + 1, n + 1):
                w = width(i, j)
                if w > maxw:
                    break
                sub = solve(j, lines_left - 1)
                if sub is not None:
                    cand = (max(w, sub[0]), [items[i:j]] + sub[1])
                    if res is None or cand[0] < res[0]:
                        res = cand
            best[key] = res
            return res
        r = solve(0, k)
        if r is not None:
            return r[1]
    return [[it] for it in items]


def skills():
    W, pad, gap = 1000, 36, 20
    cs, ch, cgap, bpad = 14, 30, 8, 18  # chip font size, chip height, gap, box padding
    layout, y = [], pad + 14
    for row in SKILL_ROWS:
        weights = [sum(len(i) + 6 for i in items) for _, _, items in row]
        avail = W - 2 * pad - gap * (len(row) - 1)
        x, boxes, row_h = pad, [], 0
        for (name, col, items), wgt in zip(row, weights):
            bw = avail * wgt / sum(weights)
            inner = bw - 2 * bpad
            lines = balanced_lines([(it, text_width(it, "sg", 400, cs) + 26) for it in items], inner, cgap)
            bh = bpad + 22 + len(lines) * ch + (len(lines) - 1) * cgap + bpad
            boxes.append((x, bw, name, col, lines, inner))
            row_h = max(row_h, bh)
            x += bw + gap
        layout.append((y, row_h, boxes))
        y += row_h + gap
    H = y - gap + pad
    s = SVG(W, H, "Skills: " + "; ".join(f"{n}: {', '.join(i)}" for row in SKILL_ROWS for n, _, i in row))
    card(s, PAPER)
    for (y, row_h, boxes) in layout:
        for (x, bw, name, col, lines, inner) in boxes:
            s.raw(f'<rect x="{x + 6}" y="{y + 6}" width="{bw:.1f}" height="{row_h}" rx="16" fill="{col}"/>'
                  f'<rect x="{x}" y="{y}" width="{bw:.1f}" height="{row_h}" rx="16" fill="#fffdf9" stroke="{INK}" stroke-width="2"/>')
            s.text(x + bpad, y + bpad + 10, name.upper(), "jb", 600, 12, INK, spacing=1.3)
            cy = y + bpad + 22
            for li, line in enumerate(lines):
                total = sum(w for _, w in line) + cgap * (len(line) - 1)
                extra = max(0, (inner - total) / len(line))
                cx = x + bpad
                for it, w in line:
                    ww = w + extra
                    tint = f'<rect x="{cx:.1f}" y="{cy}" width="{ww:.1f}" height="{ch}" rx="15" fill="{col}" fill-opacity=".45" stroke="{INK}" stroke-width="1.5"/>'
                    s.raw(tint)
                    s.text(cx + ww / 2, cy + 20, it, "sg", 400, cs, INK, anchor="middle")
                    cx += ww + cgap
                cy += ch + cgap
    s.save("skills.svg")


# --------------------------------------------------------------------------------------------- contact
def contact():
    W, H = 1000, 400
    s = SVG(W, H, "Let’s make something fun. Say hi in English or Dutch: armin.rkb@gmail.com")
    card(s)
    rnd = random.Random(3)
    # the colour room's ledge with paint dripping off it
    s.raw(f'<g clip-path="url(#card)"><rect x="0" y="0" width="{W}" height="26" fill="{PAPER}"/>')
    drips = [(70, 14, 40), (130, 22, 74), (215, 12, 30), (300, 26, 62), (395, 14, 46), (600, 20, 58), (680, 12, 30), (745, 26, 76), (830, 14, 50), (915, 20, 66)]
    cols = [PK, MT, GR, CR, AQ, OR, YL, BL]
    s.css.append(".drip{animation:drip 1.8s cubic-bezier(.3,.9,.3,1) forwards;transform-box:fill-box;transform-origin:top}@keyframes drip{from{transform:scaleY(0)}}")
    s.defs.append(lin_grad("ledge", [(0, PAPER), (1, PAPER)], 0, 0, 0, 1, "objectBoundingBox"))
    for i, (x, w, h) in enumerate(drips):
        c = cols[(i * 3) % len(cols)]
        gid = f"dg{i}"
        s.defs.append(lin_grad(gid, [(0, PAPER), (.12, PAPER), (min(.9, (30 + h * .15) / (h + 26)), c), (1, c)], 0, 0, 0, 1, "objectBoundingBox"))
        s.raw(f'<g class="drip" style="animation-delay:{(i % 5) * .12:.2f}s"><rect x="{x}" y="24" width="{w}" height="{h}" rx="{w / 2}" fill="url(#{gid})"/>'
              f'<circle cx="{x + w / 2}" cy="{24 + h + 9}" r="{w * .36:.1f}" fill="{c}"/></g>')
    s.raw("</g>")
    bigword(s, "CONTACT", 220, 320, 170, AMBER, .1)
    # paint splats that pop in at the edges
    def blob(cx, cy, r, c, delay):
        pts, n = [], 22
        for k in range(n):
            a = k / n * 2 * math.pi + rnd.uniform(-.1, .1)
            rr = r * (0.72 + rnd.uniform(0, .16) if k % 2 else 1 + rnd.uniform(0, .45 if rnd.random() < .25 else .18))
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        mid = lambda p, q: ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        d = "M%.1f,%.1f" % mid(pts[-1], pts[0])
        for k, p in enumerate(pts):
            m = mid(p, pts[(k + 1) % n])
            d += " Q%.1f,%.1f %.1f,%.1f" % (p[0], p[1], m[0], m[1])
        drops = "".join(f'<circle cx="{cx + math.cos(a) * r * rnd.uniform(1.6, 2.1):.1f}" cy="{cy + math.sin(a) * r * rnd.uniform(1.6, 2.1):.1f}" r="{rnd.uniform(2, 6):.1f}" fill="{c}"/>'
                        for a in [rnd.uniform(0, 6.28) for _ in range(6)])
        return f'<g class="splat" style="animation-delay:{delay}s"><path d="{d}Z" fill="{c}"/>{drops}</g>'
    s.css.append(".splat{animation:splat .5s cubic-bezier(.2,1.6,.4,1) forwards;transform-box:fill-box;transform-origin:center}@keyframes splat{from{transform:scale(0)}}")
    s.raw('<g clip-path="url(#card)">' + blob(95, 220, 46, YL, 1.2) + blob(915, 190, 40, PINK, 1.45) + blob(150, 345, 32, MT, 1.7) + blob(860, 335, 52, BL, 1.95) + "</g>")
    # text
    s.text(W / 2, 150, "04 — Contact", "jb", 400, 15, MUTED, anchor="middle")
    s.text(W / 2, 216, "Let’s make", "sg", 700, 64, TEXT, anchor="middle", spacing=-2.4)
    w2 = text_width("something fun.", "sg", 700, 64, -2.4)
    s.defs.append(lin_grad("fun", [(0, BLUE), (.45, LILAC), (.7, PINK), (1, AMBER)], W / 2 - w2 / 2, W / 2 + w2 / 2))
    s.use("sg", 700, "something fun.")
    s.raw(f'<text x="{W / 2}" y="282" text-anchor="middle" font-family="Space Grotesk" font-weight="700" font-size="64" letter-spacing="-2.4" fill="url(#fun)">something fun.</text>')
    s.text(W / 2, 318, "Say hi in English or Dutch.", "sg", 400, 17, MUTED, anchor="middle")
    mail = "armin.rkb@gmail.com"
    mw = text_width(mail, "sg", 600, 18) + 48
    s.raw(f'<rect x="{W / 2 - mw / 2:.1f}" y="336" width="{mw:.0f}" height="44" rx="22" fill="{TEXT}"/>')
    s.text(W / 2, 364, mail, "sg", 600, 18, BG, anchor="middle")
    s.save("contact.svg")


if __name__ == "__main__":
    photo = sys.argv[1] if len(sys.argv) > 1 else os.path.join(CACHE, "armin.webp")
    if not os.path.exists(photo):
        os.makedirs(CACHE, exist_ok=True)
        urllib.request.urlretrieve("https://armin-rkb.github.io/assets/armin.webp", photo)
    banner(); experience(); projects_head(); about(photo); skills(); contact()
