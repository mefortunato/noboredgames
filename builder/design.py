"""Shared print-design primitives for NoBoredGames kits: fonts, themes, frames, ribbons, seals, patterns, icons.
Code only, no product content. Fonts in fonts/ are SIL OFL (licenses alongside)."""
import math, os, random
BW = [False]
from dataclasses import dataclass, replace
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, Color
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT_DIR = os.path.join(os.path.dirname(__file__), "fonts")
_FONTS = {
    "Display": "fredoka-700", "DisplaySemi": "fredoka-600", "DisplayMed": "fredoka-500",
    "Round": "baloo-2-700", "RoundSemi": "baloo-2-600", "RoundMed": "baloo-2-500",
    "Body": "bricolage-grotesque-400", "BodyMed": "bricolage-grotesque-500",
    "BodyBold": "bricolage-grotesque-700", "BodyBlack": "bricolage-grotesque-800",
    "Serif": "dm-serif-display-400", "Hand": "caveat-700", "HandSemi": "caveat-600",
}
for name, f in _FONTS.items():
    pdfmetrics.registerFont(TTFont(name, os.path.join(FONT_DIR, f + ".ttf")))

SAFE = 0.5 * inch
PAGES = {"Letter": letter, "A4": A4}


ALPHA = [None]  # when set, every colour made by H() carries this opacity (used for background layers)


def H(x):
    col = HexColor(x) if isinstance(x, str) else x
    if ALPHA[0] is not None and col is not None:
        col = Color(col.red, col.green, col.blue, alpha=ALPHA[0])
    return col


def FX(hexstr):
    """Fixed illustration colour; pale grey in ink-saver mode."""
    return HexColor("#E4E4E4") if BW[0] else HexColor(hexstr)


@dataclass
class Theme:
    paper: str
    ink: str
    primary: str
    secondary: str
    accent: str
    accent2: str
    soft: str
    soft2: str
    display: str = "Display"
    body: str = "Body"
    bw: bool = False

    def c(self, key):
        return HexColor(getattr(self, key))

    def ink_saver(self):
        """Ink-saving variant: white paper, black linework, pale grey tints only."""
        return replace(self, paper="#FFFFFF", ink="#111111", primary="#222222", secondary="#555555",
                       accent="#777777", accent2="#999999", soft="#F1F1F1", soft2="#E6E6E6", bw=True)


# ---------------------------------------------------------------- text helpers
def tw(text, font, size):
    return pdfmetrics.stringWidth(text, font, size)


def wrap(text, font, size, width):
    lines = []
    for para in text.split("\n"):
        words, cur = para.split(" "), ""
        for w in words:
            t = (cur + " " + w).strip()
            if tw(t, font, size) <= width or not cur:
                cur = t
            else:
                lines.append(cur); cur = w
        lines.append(cur)
    return lines


def fit_size(text, font, max_size, width, min_size=6):
    s = max_size
    while s > min_size and tw(text, font, s) > width:
        s -= 0.25
    return s


def fit_block(text, font, max_size, width, height, leading=1.15, min_size=6):
    """Largest size so the wrapped block fits a box. Returns (size, lines)."""
    s = max_size
    while s >= min_size:
        lines = wrap(text, font, s, width)
        if len(lines) * s * leading <= height and all(tw(l, font, s) <= width for l in lines):
            return s, lines
        s -= 0.25
    return min_size, wrap(text, font, min_size, width)


def draw_block(c, text, font, size, x, y_top, width, color, leading=1.25, align="left"):
    lines = wrap(text, font, size, width)
    c.setFont(font, size); c.setFillColor(H(color))
    y = y_top - size
    for l in lines:
        if align == "center":
            c.drawCentredString(x + width / 2, y, l)
        else:
            c.drawString(x, y, l)
        y -= size * leading
    return y + size * leading - size * 0.3  # bottom of block


def spaced(c, text, x, y, font, size, spacing, color, align="center"):
    """Letter-spaced caps label."""
    c.setFont(font, size); c.setFillColor(H(color))
    total = sum(tw(ch, font, size) for ch in text) + spacing * (len(text) - 1)
    cx = x - total / 2 if align == "center" else x
    for ch in text:
        c.drawString(cx, y, ch); cx += tw(ch, font, size) + spacing
    return total


# ---------------------------------------------------------------- shapes
def poly(c, pts, fill=None, stroke=None, lw=1, close=True):
    p = c.beginPath(); p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    if close:
        p.close()
    _paint(c, p, fill, stroke, lw)


def _paint(c, p, fill, stroke, lw=1):
    if fill is not None:
        c.setFillColor(H(fill))
    if stroke is not None:
        c.setStrokeColor(H(stroke)); c.setLineWidth(lw)
    c.drawPath(p, fill=1 if fill is not None else 0, stroke=1 if stroke is not None else 0)


def star_pts(cx, cy, r, n=5, inner=0.45, rot=90):
    pts = []
    for i in range(n * 2):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180 / n)
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    return pts


def star(c, cx, cy, r, fill, stroke=None, n=5, inner=0.45, rot=90, lw=1):
    poly(c, star_pts(cx, cy, r, n, inner, rot), fill, stroke, lw)


def sparkle(c, cx, cy, r, fill):
    star(c, cx, cy, r, fill, n=4, inner=0.28)


def shadow_rect(c, x, y, w, h, r, fill, shadow="#000000", alpha=0.12, off=3, stroke=None, lw=1):
    c.saveState(); c.setFillColor(H(shadow)); c.setFillAlpha(alpha)
    c.roundRect(x + off * 0.6, y - off, w, h, r, stroke=0, fill=1); c.restoreState()
    c.setFillColor(H(fill))
    if stroke:
        c.setStrokeColor(H(stroke)); c.setLineWidth(lw)
    c.roundRect(x, y, w, h, r, stroke=1 if stroke else 0, fill=1)


def ribbon(c, cx, y, w, h, text, fill, text_color, font="Display", size=None, fold="#000000"):
    """Banner with folded swallowtail ends; y is the banner's vertical centre."""
    tail, depth = h * 0.9, h * 0.32
    for sgn in (-1, 1):
        x0 = cx + sgn * (w / 2 - tail * 0.35)
        x1 = cx + sgn * (w / 2 + tail * 0.9)
        poly(c, [(x0, y - h / 2 - depth), (x1, y - h / 2 - depth), (x1 - sgn * tail * 0.45, y - depth * 0.6 + 0),
                 (x1, y + h / 2 - depth), (x0, y + h / 2 - depth)], fill)
        c.saveState(); c.setFillColor(H(fold)); c.setFillAlpha(0.25)
        poly(c, [(x0, y - h / 2 - depth), (x0, y + h / 2 - depth), (x0, y + h / 2 - depth)], H(fold))
        c.restoreState()
        c.saveState(); c.setFillColor(H(fold)); c.setFillAlpha(0.35)
        p = c.beginPath(); xm = cx + sgn * w / 2
        p.moveTo(xm, y - h / 2); p.lineTo(x0, y - h / 2 - depth); p.lineTo(xm - sgn * 0.01, y - h / 2 - depth); p.close()
        c.drawPath(p, fill=1, stroke=0); c.restoreState()
    c.setFillColor(H(fill)); c.rect(cx - w / 2, y - h / 2, w, h, stroke=0, fill=1)
    c.saveState(); c.setStrokeColor(H(text_color)); c.setStrokeAlpha(0.45); c.setLineWidth(0.6); c.setDash(2, 2)
    c.line(cx - w / 2 + 4, y + h / 2 - 3.5, cx + w / 2 - 4, y + h / 2 - 3.5)
    c.line(cx - w / 2 + 4, y - h / 2 + 3.5, cx + w / 2 - 4, y - h / 2 + 3.5); c.restoreState()
    size = size or fit_size(text, font, h * 0.58, w - h)
    c.setFont(font, size); c.setFillColor(H(text_color))
    c.drawCentredString(cx, y - size * 0.35, text)


def seal(c, cx, cy, r, fill, ring, lines, font="Display", text_color="#FFFFFF", points=24):
    star(c, cx, cy, r, fill, n=points, inner=0.86)
    c.setStrokeColor(H(ring)); c.setLineWidth(1.1); c.setDash(1.5, 2)
    c.circle(cx, cy, r * 0.74, stroke=1, fill=0); c.setDash()
    n = len(lines); sizes = [r * 0.42 if i == 0 else r * 0.24 for i in range(n)]
    tot = sum(sizes) * 1.05; y = cy + tot / 2
    for t, s in zip(lines, sizes):
        s = fit_size(t, font, s, r * 1.3); y -= s
        c.setFont(font, s); c.setFillColor(H(text_color)); c.drawCentredString(cx, y + s * 0.15, t); y -= s * 0.05


def number_dot(c, cx, cy, r, n, fill, color, font="Display"):
    c.setFillColor(H(fill)); c.circle(cx, cy, r, stroke=0, fill=1)
    s = r * 1.15 if len(str(n)) < 2 else r
    c.setFont(font, s); c.setFillColor(H(color)); c.drawCentredString(cx, cy - s * 0.36, str(n))


def dotted_line(c, x0, y, x1, color, lw=0.8):
    c.saveState(); c.setStrokeColor(H(color)); c.setLineWidth(lw); c.setDash(0.1, 3.2); c.setLineCap(1)
    c.line(x0, y, x1, y); c.restoreState()


def write_line(c, x0, y, x1, color, lw=0.7):
    c.setStrokeColor(H(color)); c.setLineWidth(lw); c.line(x0, y, x1, y)


def cut_rect(c, x, y, w, h, color="#9A9A9A", r=0):
    c.saveState(); c.setStrokeColor(H(color)); c.setLineWidth(0.6); c.setDash(4, 3)
    if r:
        c.roundRect(x, y, w, h, r, stroke=1, fill=0)
    else:
        c.rect(x, y, w, h, stroke=1, fill=0)
    c.restoreState()


def scissors(c, x, y, s, color):
    c.saveState(); c.setStrokeColor(H(color)); c.setLineWidth(s * 0.09)
    c.circle(x - s * 0.32, y + s * 0.18, s * 0.16, fill=0); c.circle(x - s * 0.32, y - s * 0.18, s * 0.16, fill=0)
    c.line(x - s * 0.18, y + s * 0.12, x + s * 0.4, y - s * 0.12); c.line(x - s * 0.18, y - s * 0.12, x + s * 0.4, y + s * 0.12)
    c.restoreState()


# ---------------------------------------------------------------- backgrounds & frames
def paper(c, W, Hh, theme, pattern=None, seed=1, density=1.0, alpha=0.13):
    c.setFillColor(theme.c("paper")); c.rect(0, 0, W, Hh, stroke=0, fill=1)
    if theme.bw or not pattern:
        return
    rnd = random.Random(seed)
    c.saveState(); ALPHA[0] = alpha
    cols = [theme.primary, theme.secondary, theme.accent, theme.accent2]
    if pattern == "confetti":
        for _ in range(int(220 * density)):
            x, y = rnd.uniform(0, W), rnd.uniform(0, Hh); col = rnd.choice(cols); k = rnd.random()
            c.setFillColor(H(col))
            if k < 0.4:
                c.saveState(); c.translate(x, y); c.rotate(rnd.uniform(0, 180)); c.rect(-3, -1.2, 6, 2.4, stroke=0, fill=1); c.restoreState()
            elif k < 0.75:
                c.circle(x, y, rnd.uniform(1, 2.2), stroke=0, fill=1)
            else:
                sparkle(c, x, y, rnd.uniform(2.5, 4.5), col)
    elif pattern == "dots":
        step = 14
        for i in range(int(W / step) + 2):
            for j in range(int(Hh / step) + 2):
                c.setFillColor(theme.c("primary")); c.circle(i * step + (j % 2) * step / 2, j * step, 0.9, stroke=0, fill=1)
    elif pattern == "snow":
        for _ in range(int(70 * density)):
            snowflake(c, rnd.uniform(0, W), rnd.uniform(0, Hh), rnd.uniform(4, 9), H(rnd.choice(cols)), lw=0.8)
    elif pattern == "stripes":
        c.setFillColor(theme.c("primary"))
        for i in range(-int(Hh / 18), int(W / 18) + 2):
            x = i * 18; poly(c, [(x, 0), (x + 6, 0), (x + 6 + Hh, Hh), (x + Hh, Hh)], theme.primary)
    ALPHA[0] = None; c.restoreState()


def frame(c, W, Hh, theme, style="double", inset=None, corner="star"):
    i = inset if inset is not None else SAFE * 0.55
    c.setStrokeColor(theme.c("primary")); c.setLineWidth(2.2)
    c.roundRect(i, i, W - 2 * i, Hh - 2 * i, 10, stroke=1, fill=0)
    if style in ("double", "marquee"):
        c.setStrokeColor(theme.c("accent")); c.setLineWidth(0.8)
        c.roundRect(i + 5, i + 5, W - 2 * i - 10, Hh - 2 * i - 10, 7, stroke=1, fill=0)
    if style == "marquee":
        n_w, n_h = int((W - 2 * i) / 15), int((Hh - 2 * i) / 15)
        bulb = theme.accent if not theme.bw else "#FFFFFF"
        for k in range(1, n_w):
            for yy in (i, Hh - i):
                bulb_dot(c, i + k * (W - 2 * i) / n_w, yy, 2.4, bulb, theme)
        for k in range(1, n_h):
            for xx in (i, W - i):
                bulb_dot(c, xx, i + k * (Hh - 2 * i) / n_h, 2.4, bulb, theme)
    for (x, y) in [(i, i), (W - i, i), (i, Hh - i), (W - i, Hh - i)]:
        if corner == "star":
            c.setFillColor(theme.c("paper")); c.circle(x, y, 9, stroke=0, fill=1)
            star(c, x, y, 8, theme.accent if not theme.bw else "#FFFFFF", stroke=theme.primary, lw=1)
        elif corner == "snow":
            c.setFillColor(theme.c("paper")); c.circle(x, y, 10, stroke=0, fill=1)
            snowflake(c, x, y, 9, theme.c("primary"), lw=1.2)


def bulb_dot(c, x, y, r, col, theme):
    c.setFillColor(H(col)); c.setStrokeColor(theme.c("primary")); c.setLineWidth(0.6)
    c.circle(x, y, r, stroke=1, fill=1)
    if not theme.bw:
        c.saveState(); c.setFillColor(HexColor("#FFFFFF")); c.setFillAlpha(0.7); c.circle(x - r * 0.3, y + r * 0.3, r * 0.35, stroke=0, fill=1); c.restoreState()


def footer(c, W, theme, text="NoBoredGames", page=None, y=None):
    y = y if y is not None else SAFE * 0.55 - 12 + 22
    y = SAFE * 0.55 + 9
    label = text + ("  •  " + str(page) if page else "")
    c.setFont("BodyBold", 6.5); w = tw(label, "BodyBold", 6.5)
    c.setFillColor(theme.c("paper")); c.rect(W / 2 - w / 2 - 6, y - 6.5, w + 12, 13, stroke=0, fill=1)
    c.setFillColor(theme.c("secondary")); c.drawCentredString(W / 2, y - 2.2, label)


def page_header(c, W, Hh, theme, eyebrow, title, sub=None, top=None, ribbon_fill=None):
    """Eyebrow label + display title + optional ribbon subtitle. Returns y below header."""
    y = (top if top is not None else Hh - SAFE - 14)
    spaced(c, eyebrow.upper(), W / 2, y, "BodyBold", 8, 2.6, theme.secondary)
    sparkle(c, W / 2 - tw(eyebrow.upper(), "BodyBold", 8) / 2 - 2.6 * len(eyebrow) / 2 - 12, y + 3, 4, theme.accent if not theme.bw else theme.secondary)
    sparkle(c, W / 2 + tw(eyebrow.upper(), "BodyBold", 8) / 2 + 2.6 * len(eyebrow) / 2 + 12, y + 3, 4, theme.accent if not theme.bw else theme.secondary)
    size = fit_size(title, theme.display, 34, W - 2 * SAFE - 40)
    y -= size + 6
    c.setFont(theme.display, size); c.setFillColor(theme.c("primary")); c.drawCentredString(W / 2, y, title)
    if sub:
        y -= 24
        ribbon(c, W / 2, y, min(W * 0.55, tw(sub, "DisplaySemi", 12) + 50), 20, sub,
               ribbon_fill or theme.secondary, "#FFFFFF" if not theme.bw else "#FFFFFF", font="DisplaySemi", size=11.5)
        y -= 20
    return y - 10


# ---------------------------------------------------------------- icon library (all drawn in code)
def _lw(s):
    return max(0.6, s * 0.045)


def icon(c, name, x, y, s, theme, main=None, alt=None):
    """Draw icon `name` centred on (x, y) inside an s x s box."""
    main = main or theme.primary; alt = alt or theme.accent
    BW[0] = theme.bw
    if theme.bw:
        main, alt = ("#333333", "#999999") if name in ("zzz", "snowflake", "firework", "confetti") else ("#FFFFFF", "#DDDDDD")
    ink = theme.ink
    f = ICONS.get(name)
    c.saveState(); f(c, x, y, s, H(main), H(alt), H(ink)); c.restoreState()


def _clock(c, x, y, s, m, a, k):
    r = s * 0.42
    c.setFillColor(a); c.setStrokeColor(k); c.setLineWidth(_lw(s))
    c.circle(x - r * 0.62, y + r * 0.82, r * 0.28, stroke=1, fill=1); c.circle(x + r * 0.62, y + r * 0.82, r * 0.28, stroke=1, fill=1)
    c.setFillColor(m); c.circle(x, y, r, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.circle(x, y, r * 0.78, stroke=1, fill=1)
    for i in range(12):
        ang = math.radians(i * 30); r0 = r * (0.62 if i % 3 == 0 else 0.68)
        c.setLineWidth(_lw(s) * (1.2 if i % 3 == 0 else 0.7))
        c.line(x + r0 * math.cos(ang), y + r0 * math.sin(ang), x + r * 0.74 * math.cos(ang), y + r * 0.74 * math.sin(ang))
    c.setLineCap(1); c.setLineWidth(_lw(s) * 1.6); c.line(x, y, x - r * 0.1, y + r * 0.45)
    c.setLineWidth(_lw(s) * 1.1); c.line(x, y, x - r * 0.05, y + r * 0.62)
    c.setFillColor(k); c.circle(x, y, r * 0.07, stroke=0, fill=1)


def _moon(c, x, y, s, m, a, k):
    from reportlab.pdfgen.canvas import FILL_EVEN_ODD
    r = s * 0.4; bx, by, br = x + r * 0.5, y + r * 0.32, r * 0.8
    c.saveState(); cp = c.beginPath(); cp.circle(x, y, r); c.clipPath(cp, stroke=0)
    p = c.beginPath(); p.circle(x, y, r); p.circle(bx, by, br)
    c.setFillColor(a); c.setStrokeColor(k); c.setLineWidth(_lw(s) * 2)
    c.drawPath(p, fill=1, stroke=1, fillMode=FILL_EVEN_ODD); c.restoreState()
    star(c, x + r * 0.72, y + r * 0.6, r * 0.24, m, stroke=k, lw=_lw(s) * 0.7)
    star(c, x + r * 0.98, y + r * 0.02, r * 0.14, m, stroke=k, lw=_lw(s) * 0.6)


def _zzz(c, x, y, s, m, a, k):
    for i, (dx, dy, f) in enumerate([(-0.25, -0.2, 0.42), (0.05, 0.05, 0.32), (0.27, 0.27, 0.24)]):
        c.setFont("Display", s * f); c.setFillColor(m if i != 1 else a)
        c.drawCentredString(x + dx * s, y + dy * s, "Z")


def _sparkle_i(c, x, y, s, m, a, k):
    star(c, x - s * 0.08, y - s * 0.02, s * 0.36, a, stroke=k, n=4, inner=0.3, lw=_lw(s))
    star(c, x + s * 0.26, y + s * 0.26, s * 0.14, m, stroke=k, n=4, inner=0.3, lw=_lw(s) * 0.7)
    star(c, x + s * 0.28, y - s * 0.28, s * 0.09, m, n=4, inner=0.3)


def _calendar(c, x, y, s, m, a, k):
    w, h = s * 0.72, s * 0.7; x0, y0 = x - w / 2, y - h / 2
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(HexColor("#FFFFFF"))
    c.roundRect(x0, y0, w, h, s * 0.06, stroke=1, fill=1)
    c.setFillColor(m); c.roundRect(x0, y0 + h * 0.68, w, h * 0.32, s * 0.06, stroke=1, fill=1)
    c.setFillColor(k)
    for dx in (0.28, 0.72):
        c.roundRect(x0 + w * dx - s * 0.03, y0 + h * 0.86, s * 0.06, s * 0.16, s * 0.03, stroke=0, fill=1)
    c.setFont("Display", s * 0.32); c.setFillColor(k); c.drawCentredString(x, y0 + h * 0.16, "1")


def _popcorn(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s))
    for dx, dy, rr in [(-0.2, 0.18, 0.15), (0.0, 0.26, 0.16), (0.2, 0.18, 0.15), (-0.1, 0.32, 0.12), (0.12, 0.34, 0.12)]:
        c.setFillColor(FX("#FFF6DA")); c.circle(x + dx * s, y + dy * s, rr * s, stroke=1, fill=1)
    pts = [(x - s * 0.32, y + s * 0.12), (x + s * 0.32, y + s * 0.12), (x + s * 0.22, y - s * 0.42), (x - s * 0.22, y - s * 0.42)]
    poly(c, pts, "#FFFFFF", k, _lw(s))
    c.saveState(); p = c.beginPath(); p.moveTo(*pts[0]); [p.lineTo(*q) for q in pts[1:]]; p.close(); c.clipPath(p, stroke=0)
    c.setFillColor(m)
    for i in range(-3, 4, 2):
        c.rect(x + i * s * 0.09 - s * 0.045, y - s * 0.5, s * 0.09, s * 0.7, stroke=0, fill=1)
    c.restoreState(); poly(c, pts, None, k, _lw(s))


def _pizza(c, x, y, s, m, a, k):
    pts = [(x - s * 0.36, y + s * 0.26), (x + s * 0.36, y + s * 0.26), (x, y - s * 0.42)]
    poly(c, pts, FX("#FFD27A"), k, _lw(s))
    c.setFillColor(FX("#C98B3B")); c.setStrokeColor(k)
    c.roundRect(x - s * 0.4, y + s * 0.22, s * 0.8, s * 0.13, s * 0.06, stroke=1, fill=1)
    c.setFillColor(m)
    for dx, dy in [(-0.12, 0.08), (0.12, 0.1), (0.0, -0.12)]:
        c.circle(x + dx * s, y + dy * s, s * 0.06, stroke=1, fill=1)


def _horn(c, x, y, s, m, a, k):
    poly(c, [(x - s * 0.4, y - s * 0.05), (x + s * 0.18, y - s * 0.22), (x + s * 0.18, y + s * 0.22), (x - s * 0.4, y + s * 0.05)], m, k, _lw(s))
    c.setFillColor(a); c.setStrokeColor(k); c.ellipse(x + s * 0.12, y - s * 0.24, x + s * 0.26, y + s * 0.24, stroke=1, fill=1)
    c.setStrokeColor(a); c.setLineWidth(_lw(s) * 1.3)
    for i in range(3):
        ang = math.radians(-30 + i * 30)
        c.line(x + s * 0.3 + s * 0.04 * math.cos(ang), y + s * 0.2 * math.sin(ang), x + s * 0.44 * math.cos(ang) + s * 0.04, y + s * 0.36 * math.sin(ang))
    c.setStrokeColor(m); c.setLineWidth(_lw(s) * 0.9)
    for i in range(1, 3):
        xx = x - s * 0.4 + i * s * 0.18; c.line(xx, y - s * (0.05 + i * 0.054), xx, y + s * (0.05 + i * 0.054))


def _hat(c, x, y, s, m, a, k):
    pts = [(x - s * 0.3, y - s * 0.36), (x + s * 0.3, y - s * 0.36), (x, y + s * 0.34)]
    poly(c, pts, m, k, _lw(s))
    c.saveState(); p = c.beginPath(); p.moveTo(*pts[0]); p.lineTo(*pts[1]); p.lineTo(*pts[2]); p.close(); c.clipPath(p, stroke=0)
    c.setFillColor(a)
    for i in range(-3, 4):
        c.circle(x + i * s * 0.13, y - s * 0.1 + (i % 2) * s * 0.18, s * 0.045, stroke=0, fill=1)
    c.restoreState(); poly(c, pts, None, k, _lw(s))
    c.setFillColor(a); c.setStrokeColor(k); c.circle(x, y + s * 0.38, s * 0.08, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.roundRect(x - s * 0.34, y - s * 0.42, s * 0.68, s * 0.1, s * 0.05, stroke=1, fill=1)


def _confetti(c, x, y, s, m, a, k):
    rnd = random.Random(int(x * 7 + y))
    poly(c, [(x - s * 0.38, y - s * 0.4), (x - s * 0.1, y - s * 0.12), (x - s * 0.3, y + s * 0.0)], a, k, _lw(s))
    for _ in range(9):
        xx = x + rnd.uniform(-0.1, 0.4) * s; yy = y + rnd.uniform(-0.1, 0.4) * s
        c.saveState(); c.translate(xx, yy); c.rotate(rnd.uniform(0, 180)); c.setFillColor(rnd.choice([m, a, k]))
        c.rect(-s * 0.04, -s * 0.015, s * 0.08, s * 0.03, stroke=0, fill=1); c.restoreState()
    for _ in range(4):
        c.setFillColor(m); c.circle(x + rnd.uniform(-0.05, 0.38) * s, y + rnd.uniform(-0.05, 0.38) * s, s * 0.025, stroke=0, fill=1)


def _camera(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(m)
    c.roundRect(x - s * 0.15, y + s * 0.12, s * 0.3, s * 0.12, s * 0.03, stroke=1, fill=1)
    c.roundRect(x - s * 0.4, y - s * 0.26, s * 0.8, s * 0.48, s * 0.08, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.circle(x, y - s * 0.02, s * 0.18, stroke=1, fill=1)
    c.setFillColor(a); c.circle(x, y - s * 0.02, s * 0.1, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.circle(x + s * 0.28, y + s * 0.12, s * 0.04, stroke=0, fill=1)


def _paw(c, x, y, s, m, a, k):
    c.setFillColor(m); c.setStrokeColor(k); c.setLineWidth(_lw(s))
    c.ellipse(x - s * 0.2, y - s * 0.35, x + s * 0.2, y - s * 0.02, stroke=1, fill=1)
    for dx, dy in [(-0.27, 0.08), (-0.1, 0.24), (0.1, 0.24), (0.27, 0.08)]:
        c.circle(x + dx * s, y + dy * s, s * 0.09, stroke=1, fill=1)


def _music(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s) * 1.4); c.setFillColor(m)
    c.line(x - s * 0.12, y - s * 0.22, x - s * 0.12, y + s * 0.3); c.line(x + s * 0.24, y - s * 0.12, x + s * 0.24, y + s * 0.38)
    poly(c, [(x - s * 0.12, y + s * 0.3), (x + s * 0.24, y + s * 0.38), (x + s * 0.24, y + s * 0.26), (x - s * 0.12, y + s * 0.18)], k)
    c.setLineWidth(_lw(s)); c.ellipse(x - s * 0.32, y - s * 0.32, x - s * 0.1, y - s * 0.14, stroke=1, fill=1)
    c.setFillColor(a); c.ellipse(x + s * 0.04, y - s * 0.22, x + s * 0.26, y - s * 0.04, stroke=1, fill=1)


def _phone(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(m)
    c.roundRect(x - s * 0.2, y - s * 0.4, s * 0.4, s * 0.8, s * 0.07, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.rect(x - s * 0.15, y - s * 0.28, s * 0.3, s * 0.58, stroke=0, fill=1)
    c.setFillColor(a); c.roundRect(x - s * 0.11, y + s * 0.08, s * 0.2, s * 0.1, s * 0.04, stroke=0, fill=1)
    c.roundRect(x - s * 0.08, y - s * 0.08, s * 0.2, s * 0.1, s * 0.04, stroke=0, fill=1)
    c.setFillColor(k); c.circle(x, y - s * 0.34, s * 0.025, stroke=0, fill=1)


def _speech(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(HexColor("#FFFFFF"))
    p = c.beginPath(); p.roundRect(x - s * 0.4, y - s * 0.16, s * 0.8, s * 0.5, s * 0.14)
    c.drawPath(p, fill=1, stroke=1)
    poly(c, [(x - s * 0.2, y - s * 0.15), (x - s * 0.3, y - s * 0.38), (x - s * 0.02, y - s * 0.15)], "#FFFFFF", k, _lw(s))
    c.setFillColor(HexColor("#FFFFFF")); c.rect(x - s * 0.19, y - s * 0.17, s * 0.16, s * 0.04, stroke=0, fill=1)
    for i in range(3):
        c.setFillColor(m if i != 1 else a); c.circle(x - s * 0.18 + i * s * 0.18, y + s * 0.09, s * 0.055, stroke=0, fill=1)


def _balloon(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s) * 0.8)
    p = c.beginPath(); p.moveTo(x, y - s * 0.16); p.curveTo(x - s * 0.1, y - s * 0.28, x + s * 0.1, y - s * 0.36, x - s * 0.02, y - s * 0.48)
    c.drawPath(p, stroke=1, fill=0)
    c.setLineWidth(_lw(s)); c.setFillColor(m); c.ellipse(x - s * 0.26, y - s * 0.14, x + s * 0.26, y + s * 0.46, stroke=1, fill=1)
    poly(c, [(x - s * 0.05, y - s * 0.2), (x + s * 0.05, y - s * 0.2), (x, y - s * 0.13)], m, k, _lw(s))
    c.setFillColor(HexColor("#FFFFFF")); c.saveState(); c.setFillAlpha(0.7)
    c.ellipse(x - s * 0.16, y + s * 0.2, x - s * 0.07, y + s * 0.36, stroke=0, fill=1); c.restoreState()


def _dumbbell(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(a)
    c.rect(x - s * 0.25, y - s * 0.04, s * 0.5, s * 0.08, stroke=1, fill=1)
    c.setFillColor(m)
    for sg in (-1, 1):
        c.roundRect(x + sg * s * 0.3 - s * 0.07, y - s * 0.22, s * 0.14, s * 0.44, s * 0.03, stroke=1, fill=1)
        c.roundRect(x + sg * s * 0.42 - s * 0.04, y - s * 0.14, s * 0.08, s * 0.28, s * 0.02, stroke=1, fill=1)


def _globe(c, x, y, s, m, a, k):
    r = s * 0.38; c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(m); c.circle(x, y, r, stroke=1, fill=1)
    c.saveState(); p = c.beginPath(); p.circle(x, y, r); c.clipPath(p, stroke=0); c.setFillColor(a)
    c.ellipse(x - r * 0.7, y - r * 0.1, x - r * 0.05, y + r * 0.7, stroke=0, fill=1)
    c.ellipse(x + r * 0.05, y - r * 0.8, x + r * 0.7, y + r * 0.05, stroke=0, fill=1); c.restoreState()
    c.setLineWidth(_lw(s) * 0.6); c.ellipse(x - r * 0.45, y - r, x + r * 0.45, y + r, stroke=1, fill=0); c.line(x - r, y, x + r, y)
    c.setLineWidth(_lw(s)); c.circle(x, y, r, stroke=1, fill=0)


def _firework(c, x, y, s, m, a, k):
    c.setLineCap(1)
    for i in range(12):
        ang = math.radians(i * 30); col = m if i % 2 == 0 else a
        c.setStrokeColor(col); c.setLineWidth(_lw(s) * 1.3)
        c.line(x + s * 0.12 * math.cos(ang), y + s * 0.12 * math.sin(ang), x + s * 0.36 * math.cos(ang), y + s * 0.36 * math.sin(ang))
        c.setFillColor(col); c.circle(x + s * 0.44 * math.cos(ang), y + s * 0.44 * math.sin(ang), s * 0.035, stroke=0, fill=1)
    star(c, x, y, s * 0.1, a, stroke=k, lw=_lw(s) * 0.6)


def _dice(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s))
    for dx, dy, col, pips in [(-0.13, -0.08, m, 5), (0.15, 0.12, a, 3)]:
        c.saveState(); c.translate(x + dx * s, y + dy * s); c.rotate(-12 if dx < 0 else 14)
        c.setFillColor(col); c.roundRect(-s * 0.2, -s * 0.2, s * 0.4, s * 0.4, s * 0.07, stroke=1, fill=1)
        c.setFillColor(HexColor("#FFFFFF"))
        pp = {5: [(-1, -1), (1, 1), (0, 0), (-1, 1), (1, -1)], 3: [(-1, -1), (0, 0), (1, 1)]}[pips]
        for px, py in pp:
            c.circle(px * s * 0.1, py * s * 0.1, s * 0.035, stroke=0, fill=1)
        c.restoreState()


def _candy(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s))
    for sg in (-1, 1):
        poly(c, [(x + sg * s * 0.18, y), (x + sg * s * 0.42, y + s * 0.16), (x + sg * s * 0.42, y - s * 0.16)], a, k, _lw(s))
    c.setFillColor(m); c.ellipse(x - s * 0.22, y - s * 0.16, x + s * 0.22, y + s * 0.16, stroke=1, fill=1)
    c.saveState(); p = c.beginPath(); p.ellipse(x - s * 0.22, y - s * 0.16, s * 0.44, s * 0.32); c.clipPath(p, stroke=0)
    c.setStrokeColor(HexColor("#FFFFFF")); c.setLineWidth(s * 0.05)
    for i in range(-3, 4):
        c.line(x + i * s * 0.1 - s * 0.1, y - s * 0.2, x + i * s * 0.1 + s * 0.1, y + s * 0.2)
    c.restoreState(); c.setStrokeColor(k); c.ellipse(x - s * 0.22, y - s * 0.16, x + s * 0.22, y + s * 0.16, stroke=1, fill=0)


def _heart(c, x, y, s, m, a, k):
    p = c.beginPath(); p.moveTo(x, y - s * 0.34)
    p.curveTo(x - s * 0.5, y, x - s * 0.3, y + s * 0.42, x, y + s * 0.18)
    p.curveTo(x + s * 0.3, y + s * 0.42, x + s * 0.5, y, x, y - s * 0.34); p.close()
    _paint(c, p, m, k, _lw(s))
    c.saveState(); c.setFillColor(HexColor("#FFFFFF")); c.setFillAlpha(0.6)
    c.ellipse(x - s * 0.24, y + s * 0.06, x - s * 0.12, y + s * 0.2, stroke=0, fill=1); c.restoreState()


def _mug(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s) * 1.4); c.setFillColor(m)
    c.circle(x + s * 0.27, y - s * 0.08, s * 0.12, stroke=1, fill=0)
    c.setLineWidth(_lw(s)); c.roundRect(x - s * 0.3, y - s * 0.34, s * 0.5, s * 0.5, s * 0.07, stroke=1, fill=1)
    c.setFillColor(FX("#7A4A2A")); c.ellipse(x - s * 0.27, y + s * 0.1, x + s * 0.17, y + s * 0.18, stroke=1, fill=1)
    _heart(c, x - s * 0.05, y - s * 0.1, s * 0.25, a, a, k)
    c.setStrokeColor(k); c.setLineWidth(_lw(s) * 0.8)
    for dx in (-0.14, 0.04):
        p = c.beginPath(); p.moveTo(x + dx * s, y + s * 0.22)
        p.curveTo(x + dx * s - s * 0.07, y + s * 0.3, x + dx * s + s * 0.07, y + s * 0.36, x + dx * s, y + s * 0.44)
        c.drawPath(p, stroke=1, fill=0)


def _gift(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(m)
    c.rect(x - s * 0.32, y - s * 0.36, s * 0.64, s * 0.46, stroke=1, fill=1)
    c.rect(x - s * 0.37, y + s * 0.1, s * 0.74, s * 0.14, stroke=1, fill=1)
    c.setFillColor(a); c.rect(x - s * 0.06, y - s * 0.36, s * 0.12, s * 0.6, stroke=1, fill=1)
    for sg in (-1, 1):
        p = c.beginPath(); p.moveTo(x, y + s * 0.24)
        p.curveTo(x + sg * s * 0.3, y + s * 0.5, x + sg * s * 0.34, y + s * 0.24, x, y + s * 0.24)
        _paint(c, p, a, k, _lw(s))


def _cookie(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(FX("#D9A066")); c.circle(x, y, s * 0.38, stroke=1, fill=1)
    c.setFillColor(FX("#5B3A22"))
    for dx, dy in [(-0.15, 0.12), (0.12, 0.18), (0.05, -0.05), (-0.18, -0.15), (0.2, -0.14), (-0.02, 0.28)]:
        c.circle(x + dx * s, y + dy * s, s * 0.045, stroke=0, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); poly(c, [(x + s * 0.2, y + s * 0.32), (x + s * 0.4, y + s * 0.1), (x + s * 0.42, y + s * 0.36)], "#FFFFFF")


def _snowflake_i(c, x, y, s, m, a, k):
    snowflake(c, x, y, s * 0.42, m, lw=_lw(s) * 1.4)


def snowflake(c, x, y, r, col, lw=1):
    c.saveState(); c.setStrokeColor(H(col)); c.setLineWidth(lw); c.setLineCap(1)
    for i in range(6):
        ang = math.radians(90 + i * 60); ca, sa = math.cos(ang), math.sin(ang)
        c.line(x, y, x + r * ca, y + r * sa)
        for t in (0.5, 0.75):
            bx, by = x + r * t * ca, y + r * t * sa
            for d in (-40, 40):
                a2 = ang + math.radians(d)
                c.line(bx, by, bx + r * 0.25 * math.cos(a2), by + r * 0.25 * math.sin(a2))
    c.restoreState()


def _tree(c, x, y, s, m, a, k):
    c.setFillColor(FX("#7A4A2A")); c.setStrokeColor(k); c.setLineWidth(_lw(s))
    c.rect(x - s * 0.06, y - s * 0.44, s * 0.12, s * 0.1, stroke=1, fill=1)
    for i, (w, yb) in enumerate([(0.8, -0.34), (0.62, -0.12), (0.44, 0.08)]):
        poly(c, [(x - s * w / 2, y + s * yb), (x + s * w / 2, y + s * yb), (x, y + s * (yb + 0.3))], m, k, _lw(s))
    for dx, dy in [(-0.15, -0.24), (0.14, -0.2), (-0.05, -0.02), (0.1, 0.13)]:
        c.setFillColor(a); c.circle(x + dx * s, y + dy * s, s * 0.035, stroke=0, fill=1)
    star(c, x, y + s * 0.4, s * 0.09, a, stroke=k, lw=_lw(s) * 0.6)


def _ornament(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(a)
    c.rect(x - s * 0.08, y + s * 0.26, s * 0.16, s * 0.1, stroke=1, fill=1)
    c.circle(x, y + s * 0.42, s * 0.05, stroke=1, fill=0)
    c.setFillColor(m); c.circle(x, y - s * 0.04, s * 0.32, stroke=1, fill=1)
    c.saveState(); p = c.beginPath(); p.circle(x, y - s * 0.04, s * 0.32); c.clipPath(p, stroke=0)
    c.setFillColor(a); c.rect(x - s * 0.4, y - s * 0.1, s * 0.8, s * 0.1, stroke=0, fill=1)
    c.setFillColor(HexColor("#FFFFFF"))
    for i in range(-2, 3):
        c.circle(x + i * s * 0.13, y + s * 0.12, s * 0.025, stroke=0, fill=1)
    c.restoreState(); c.circle(x, y - s * 0.04, s * 0.32, stroke=1, fill=0)


def _stocking(c, x, y, s, m, a, k):
    p = c.beginPath(); p.moveTo(x - s * 0.12, y + s * 0.3); p.lineTo(x + s * 0.14, y + s * 0.3); p.lineTo(x + s * 0.14, y - s * 0.08)
    p.curveTo(x + s * 0.14, y - s * 0.3, x - s * 0.05, y - s * 0.44, x - s * 0.3, y - s * 0.36)
    p.curveTo(x - s * 0.42, y - s * 0.3, x - s * 0.36, y - s * 0.12, x - s * 0.12, y - s * 0.1); p.close()
    _paint(c, p, m, k, _lw(s))
    c.setFillColor(HexColor("#FFFFFF")); c.setStrokeColor(k); c.roundRect(x - s * 0.17, y + s * 0.22, s * 0.36, s * 0.16, s * 0.05, stroke=1, fill=1)
    c.setFillColor(a); c.circle(x - s * 0.28, y - s * 0.26, s * 0.06, stroke=0, fill=1)


def _snowman(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(HexColor("#FFFFFF"))
    c.circle(x, y - s * 0.22, s * 0.22, stroke=1, fill=1); c.circle(x, y + s * 0.12, s * 0.16, stroke=1, fill=1)
    c.setFillColor(k); c.rect(x - s * 0.13, y + s * 0.26, s * 0.26, s * 0.04, stroke=0, fill=1)
    c.rect(x - s * 0.09, y + s * 0.28, s * 0.18, s * 0.16, stroke=0, fill=1)
    c.setFillColor(a); poly(c, [(x, y + s * 0.13), (x + s * 0.18, y + s * 0.1), (x, y + s * 0.08)], a)
    c.setFillColor(m); c.rect(x - s * 0.17, y - s * 0.03, s * 0.34, s * 0.07, stroke=1, fill=1)
    c.setFillColor(k)
    for dy in (-0.14, -0.26):
        c.circle(x, y + dy * s, s * 0.025, stroke=0, fill=1)
    for dx in (-0.06, 0.06):
        c.circle(x + dx * s, y + s * 0.17, s * 0.02, stroke=0, fill=1)


def _mitten(c, x, y, s, m, a, k):
    p = c.beginPath(); p.moveTo(x - s * 0.2, y - s * 0.22); p.lineTo(x - s * 0.2, y + s * 0.18)
    p.curveTo(x - s * 0.2, y + s * 0.44, x + s * 0.2, y + s * 0.44, x + s * 0.2, y + s * 0.18)
    p.lineTo(x + s * 0.2, y + s * 0.06); p.curveTo(x + s * 0.38, y + s * 0.14, x + s * 0.4, y - s * 0.02, x + s * 0.2, y - s * 0.1)
    p.lineTo(x + s * 0.2, y - s * 0.22); p.close(); _paint(c, p, m, k, _lw(s))
    c.setFillColor(a); c.setStrokeColor(k); c.roundRect(x - s * 0.24, y - s * 0.4, s * 0.48, s * 0.2, s * 0.04, stroke=1, fill=1)
    snowflake(c, x, y + s * 0.12, s * 0.1, HexColor("#FFFFFF"), lw=_lw(s) * 0.7)


def _bell(c, x, y, s, m, a, k):
    p = c.beginPath(); p.moveTo(x - s * 0.34, y - s * 0.22)
    p.curveTo(x - s * 0.2, y - s * 0.12, x - s * 0.26, y + s * 0.34, x, y + s * 0.34)
    p.curveTo(x + s * 0.26, y + s * 0.34, x + s * 0.2, y - s * 0.12, x + s * 0.34, y - s * 0.22); p.close()
    _paint(c, p, a, k, _lw(s)); c.setFillColor(m); c.setStrokeColor(k); c.circle(x, y - s * 0.28, s * 0.07, stroke=1, fill=1)
    c.setFillColor(m); c.circle(x, y + s * 0.38, s * 0.05, stroke=1, fill=1)


def _gingerbread(c, x, y, s, m, a, k):
    col = FX("#C47A3D")
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(col)
    c.circle(x, y + s * 0.26, s * 0.14, stroke=1, fill=1)
    p = c.beginPath(); p.roundRect(x - s * 0.17, y - s * 0.24, s * 0.34, s * 0.4, s * 0.08); _paint(c, p, col, k, _lw(s))
    for sg in (-1, 1):
        c.saveState(); c.translate(x + sg * s * 0.24, y + s * 0.06); c.rotate(sg * 20)
        c.setFillColor(col); c.roundRect(-s * 0.12, -s * 0.06, s * 0.24, s * 0.12, s * 0.06, stroke=1, fill=1); c.restoreState()
        c.saveState(); c.translate(x + sg * s * 0.1, y - s * 0.3); c.rotate(sg * -10)
        c.setFillColor(col); c.roundRect(-s * 0.07, -s * 0.12, s * 0.14, s * 0.22, s * 0.06, stroke=1, fill=1); c.restoreState()
    c.setFillColor(col); c.rect(x - s * 0.14, y - s * 0.2, s * 0.28, s * 0.3, stroke=0, fill=1)
    c.setFillColor(m)
    for dy in (0.0, -0.12):
        c.circle(x, y + dy * s, s * 0.03, stroke=0, fill=1)
    c.setFillColor(HexColor("#FFFFFF"))
    for dx in (-0.05, 0.05):
        c.circle(x + dx * s, y + s * 0.29, s * 0.02, stroke=0, fill=1)
    c.setStrokeColor(HexColor("#FFFFFF")); c.setLineWidth(_lw(s) * 0.8); c.arc(x - s * 0.06, y + s * 0.15, x + s * 0.06, y + s * 0.25, 200, 140)


def _key(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(a)
    c.circle(x - s * 0.22, y, s * 0.16, stroke=1, fill=1); c.setFillColor(HexColor("#FFFFFF")); c.circle(x - s * 0.22, y, s * 0.06, stroke=1, fill=1)
    c.setFillColor(a); c.rect(x - s * 0.07, y - s * 0.04, s * 0.45, s * 0.08, stroke=1, fill=1)
    c.rect(x + s * 0.24, y - s * 0.14, s * 0.06, s * 0.1, stroke=1, fill=1); c.rect(x + s * 0.32, y - s * 0.12, s * 0.06, s * 0.08, stroke=1, fill=1)


def _tape(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(m); c.circle(x, y, s * 0.34, stroke=1, fill=1)
    c.setFillColor(HexColor("#FFFFFF")); c.circle(x, y, s * 0.16, stroke=1, fill=1)
    poly(c, [(x + s * 0.3, y - s * 0.16), (x + s * 0.46, y - s * 0.4), (x + s * 0.2, y - s * 0.4), (x + s * 0.12, y - s * 0.3)], a, k, _lw(s))


def _battery(c, x, y, s, m, a, k):
    c.setStrokeColor(k); c.setLineWidth(_lw(s)); c.setFillColor(HexColor("#FFFFFF"))
    c.roundRect(x - s * 0.36, y - s * 0.17, s * 0.66, s * 0.34, s * 0.05, stroke=1, fill=1)
    c.setFillColor(k); c.rect(x + s * 0.3, y - s * 0.07, s * 0.07, s * 0.14, stroke=0, fill=1)
    c.setFillColor(a); c.rect(x - s * 0.31, y - s * 0.12, s * 0.14, s * 0.24, stroke=0, fill=1)


def _sock(c, x, y, s, m, a, k):
    _stocking(c, x, y, s, a, m, k)


ICONS = {"clock": _clock, "moon": _moon, "zzz": _zzz, "sparkle": _sparkle_i, "calendar": _calendar, "popcorn": _popcorn,
         "pizza": _pizza, "horn": _horn, "hat": _hat, "confetti": _confetti, "camera": _camera, "paw": _paw,
         "music": _music, "phone": _phone, "speech": _speech, "balloon": _balloon, "dumbbell": _dumbbell,
         "globe": _globe, "firework": _firework, "dice": _dice, "candy": _candy, "heart": _heart, "mug": _mug,
         "gift": _gift, "cookie": _cookie, "snowflake": _snowflake_i, "tree": _tree, "ornament": _ornament,
         "stocking": _stocking, "snowman": _snowman, "mitten": _mitten, "bell": _bell, "gingerbread": _gingerbread,
         "key": _key, "tape": _tape, "battery": _battery, "sock": _sock}
