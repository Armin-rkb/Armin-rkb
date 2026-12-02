"""
Builds the SVG images for the GitHub profile README in the style of https://armin-rkb.github.io

    python tools/build_svgs.py

Writes banner.svg, projects.svg and skills.svg next to README.md.
Fonts (Space Grotesk, JetBrains Mono, SIL Open Font License) are downloaded to tools/.cache once and
embedded per image as a subset of only the letters that image uses, so the SVGs look the same everywhere.
Needs: pip install fonttools brotli
"""
import base64, io, math, os, random, urllib.request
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
          '<rect width="1000" height="150" fill="url(#dots)"/></g>')
    bigword(s, "PROJECTS", 380, 126, 150, PINK, .12)
    section_head(s, 58, "// projects", "Things I’ve built")
    s.save("projects.svg")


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


if __name__ == "__main__":
    banner(); projects_head(); skills()
