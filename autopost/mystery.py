"""'Mystery entry' creatives, cinematic style: black stage, one spotlight, a rim-lit silhouette in front of a
giant serif question mark, and quiet serif type. Red is only an accent.

No article or photo needed. Spec (JSON):
{
  "slug": "roadies-rebirth-wild-card",
  "show": "ROADIES REBIRTH", "badge": "WILD CARD ENTRY",
  "headline": "A new face", "headline_italic": "changes everything.",
  "fields": [["Name", "???"], ["Gang", "???"], ["Status", "Incoming"]],
  "footer": "FOLLOW FOR THE REVEAL", "story_cta_sub": "Drop your guess below",
  "caption": "...", "hashtags": ["..."]
}
Usage: python -m autopost.mystery <spec.json> [out_dir]
Writes post.jpg (4:5), story.jpg (9:16, bottom left clear for a sticker) and caption.txt.
"""
import json
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from . import config
from .creatives import POST_SIZE, PRIMARY, TALL_SIZE, font

FONTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "fonts")
BLACK = (9, 9, 11)
WHITE = (246, 242, 236)          # warm white, softer than pure white
RED = PRIMARY
RED_SOFT = (232, 84, 100)


def serif(size, weight="Bold", italic=False):
    f = ImageFont.truetype(os.path.join(FONTS, "PlayfairDisplay-Italic[wght].ttf" if italic
                                        else "PlayfairDisplay[wght].ttf"), size)
    if italic:  # the italic file names its weights "Italic", "Bold Italic", ...
        weight = "Italic" if weight == "Regular" else weight + " Italic"
    f.set_variation_by_name(weight)
    return f


def tracked(d, text, fnt, tracking):
    return sum(d.textlength(c, font=fnt) for c in text) + tracking * (len(text) - 1)


def draw_tracked(d, cx, y, text, fnt, fill, tracking):
    """Letter-spaced text centred on cx."""
    x = cx - tracked(d, text, fnt, tracking) / 2
    for c in text:
        d.text((x, y), c, font=fnt, fill=fill)
        x += d.textlength(c, font=fnt) + tracking
    return x


def centered(d, cx, y, text, fnt, fill):
    d.text((cx - d.textlength(text, font=fnt) / 2, y), text, font=fnt, fill=fill)


def _silhouette_mask(w, h):
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    hw, hh = int(w * 0.33), int(h * 0.40)
    hx = (w - hw) // 2
    d.ellipse([hx, int(h * 0.03), hx + hw, int(h * 0.03) + hh], fill=255)                 # head
    d.polygon([(w * 0.41, h * 0.36), (w * 0.59, h * 0.36), (w * 0.62, h * 0.55), (w * 0.38, h * 0.55)], fill=255)
    d.ellipse([w * 0.0, h * 0.57, w * 1.0, h * 1.55], fill=255)                             # shoulders
    d.ellipse([w * 0.22, h * 0.48, w * 0.78, h * 0.80], fill=255)                           # trapezius
    m = m.filter(ImageFilter.GaussianBlur(int(w * 0.04))).point(lambda v: 255 if v > 128 else 0)
    return m.filter(ImageFilter.GaussianBlur(1.5))


def _stage(size, fig_box, q_box):
    W, H = size
    canvas = Image.new("RGBA", size, BLACK + (255,))
    fx0, fy0, fx1, fy1 = fig_box
    fw, fh = fx1 - fx0, fy1 - fy0
    cx = (fx0 + fx1) // 2

    # giant outlined serif "?" behind everything, deep red
    q = Image.new("RGBA", size, (0, 0, 0, 0))
    qd = ImageDraw.Draw(q)
    qx0, qy0, qx1, qy1 = q_box
    qf = serif(int((qy1 - qy0) * 1.25), "Black")
    bb = qd.textbbox((0, 0), "?", font=qf)
    qd.text(((qx0 + qx1) / 2 - (bb[0] + bb[2]) / 2, qy0 - bb[1]), "?", font=qf, fill=RED + (60,),
            stroke_width=3, stroke_fill=RED + (200,))
    canvas.alpha_composite(q)

    # spotlight beam from above, with haze
    beam = Image.new("L", size, 0)
    bd = ImageDraw.Draw(beam)
    bd.polygon([(cx - 70, -20), (cx + 70, -20), (cx + fw * 0.95, fy1), (cx - fw * 0.95, fy1)], fill=255)
    beam = beam.filter(ImageFilter.GaussianBlur(70))
    fall = Image.linear_gradient("L").resize(size).point(lambda v: int(90 * (1 - v / 255) ** 1.4))
    beam = ImageChops.multiply(beam, fall)
    canvas.paste(Image.new("RGBA", size, (255, 236, 222, 255)), (0, 0), beam)

    # dust in the light
    rnd = random.Random(11)
    dust = Image.new("RGBA", size, (0, 0, 0, 0))
    dd = ImageDraw.Draw(dust)
    for _ in range(170):
        y = rnd.uniform(0, fy0 + fh * 0.5)
        spread = 70 + (fw * 0.95 - 70) * (y / fy1)
        x = cx + rnd.uniform(-spread, spread) * 0.8
        r = rnd.choice([1, 1, 1.5, 2, 2.5])
        dd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 230, rnd.randrange(40, 150)))
    canvas.alpha_composite(dust.filter(ImageFilter.GaussianBlur(0.6)))

    # silhouette: soft red aura, then a crisp light rim that is strongest on top (light from above)
    mask = _silhouette_mask(fw, fh)
    full = Image.new("L", size, 0)
    full.paste(mask, (fx0, fy0))
    aura = full.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(45)).point(lambda v: int(v * 0.55))
    canvas.paste(Image.new("RGBA", size, RED + (255,)), (0, 0), aura)
    rim = ImageChops.subtract(full.filter(ImageFilter.MaxFilter(7)), full).filter(ImageFilter.GaussianBlur(2.2))
    top_light = Image.linear_gradient("L").resize(size).point(
        lambda v: int(255 * max(0.0, 1 - max(0, v / 255 * H - fy0) / (fh * 0.55))))
    rim = ImageChops.multiply(rim, top_light)
    canvas.paste(Image.new("RGBA", size, WHITE + (255,)), (0, 0), rim)
    canvas.paste(Image.new("RGBA", size, (5, 5, 7, 255)), (0, 0), full)

    # fade the bust into the floor
    fade = Image.new("L", (1, H))
    for y in range(H):
        t = (y - (fy1 - fh * 0.34)) / (fh * 0.34)
        fade.putpixel((0, y), int(255 * max(0.0, min(1.0, t)) ** 1.3))
    over = Image.new("RGBA", size, BLACK + (0,))
    over.putalpha(fade.resize(size))
    canvas.alpha_composite(over)

    # vignette
    vig = Image.new("L", size, 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.35, -H * 0.2, W * 1.35, H * 1.15], fill=255)
    vig = ImageChops.invert(vig.filter(ImageFilter.GaussianBlur(160))).point(lambda v: int(v * 0.8))
    canvas.paste(Image.new("RGBA", size, (0, 0, 0, 255)), (0, 0), vig)
    return canvas


def _header(d, cx, y, spec, scale=1.0):
    f1 = font(int(24 * scale))
    draw_tracked(d, cx, y, spec["show"].upper(), f1, WHITE + (210,), int(9 * scale))
    y += int(46 * scale)
    f2 = font(int(22 * scale))
    badge = spec["badge"].upper()
    w = tracked(d, badge, f2, int(8 * scale))
    draw_tracked(d, cx, y, badge, f2, RED_SOFT, int(8 * scale))
    ly = y + int(14 * scale)
    gap, ln = int(26 * scale), int(70 * scale)
    d.line([(cx - w / 2 - gap - ln, ly), (cx - w / 2 - gap, ly)], fill=RED_SOFT, width=2)
    d.line([(cx + w / 2 + gap, ly), (cx + w / 2 + gap + ln, ly)], fill=RED_SOFT, width=2)


def _headline(d, cx, y, spec, s1, s2):
    f1, f2 = serif(s1, "Bold"), serif(s2, "Regular", italic=True)
    centered(d, cx, y, spec["headline"], f1, WHITE)
    y += int(s1 * 1.12)
    centered(d, cx, y, spec["headline_italic"], f2, RED_SOFT)
    return y + int(s2 * 1.3)


def _fields(d, cx, y, fields, W, scale=1.0):
    """NAME ???  |  GANG ???  |  STATUS INCOMING, as one quiet row."""
    lf, vf = font(int(20 * scale), False), serif(int(40 * scale), "Bold")
    col = (W - 240) / len(fields)
    x0 = cx - col * len(fields) / 2
    for i, (label, value) in enumerate(fields):
        ccx = x0 + col * (i + 0.5)
        draw_tracked(d, ccx, y, label.upper(), lf, WHITE + (150,), int(6 * scale))
        centered(d, ccx, y + int(34 * scale), value, vf, WHITE)
        if i:
            d.line([(x0 + col * i, y + 6), (x0 + col * i, y + int(84 * scale))], fill=WHITE + (60,), width=1)
    return y + int(100 * scale)


def _footer(d, cx, y, text, W):
    d.line([(cx - 40, y), (cx + 40, y)], fill=RED_SOFT, width=2)
    draw_tracked(d, cx, y + 26, text.upper(), font(26), WHITE + (235,), 8)


def render_post(spec, path):
    W, H = POST_SIZE
    cx = W // 2
    canvas = _stage(POST_SIZE, (cx - 300, 290, cx + 300, 960), (cx - 330, 175, cx + 330, 935))
    d = ImageDraw.Draw(canvas)
    _header(d, cx, 64, spec)
    y = _headline(d, cx, 925, spec, 100, 66)
    _footer(d, cx, y + 34, spec["footer"], W)
    draw_tracked(d, cx, H - 52, config.SITE_DISPLAY.upper(), font(18, False), WHITE + (120,), 6)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def render_story(spec, path):
    W, H = TALL_SIZE
    cx = W // 2
    canvas = _stage(TALL_SIZE, (cx - 330, 420, cx + 330, 1120), (cx - 380, 330, cx + 380, 1090))
    d = ImageDraw.Draw(canvas)
    _header(d, cx, 170, spec, 1.15)
    y = _headline(d, cx, 1040, spec, 104, 70)
    if spec.get("fields"):
        y = _fields(d, cx, y + 36, spec["fields"], W) + 10
    _footer(d, cx, y + 24, spec["footer"], W)
    if spec.get("story_cta_sub"):
        centered(d, cx, y + 100, spec["story_cta_sub"] + "  ↓", serif(34, "Regular", italic=True), WHITE + (200,))
    # everything below ~H-380 stays empty for the sticker
    canvas.convert("RGB").save(path, "JPEG", quality=94)


# ---------------------------------------------------------------- hooded figure ("UNKNOWN", rebirth)
def _smooth(mask, r):
    return mask.filter(ImageFilter.GaussianBlur(r)).point(lambda v: 255 if v > 128 else 0).filter(
        ImageFilter.GaussianBlur(1.3))


def _pts(box, pts):
    x0, y0, x1, y1 = box
    return [(x0 + (x1 - x0) * px, y0 + (y1 - y0) * py) for px, py in pts]


def _hooded_stage(size, fig_box):
    """Hooded, faceless figure with glowing red eyes; embers and fire rising from below."""
    W, H = size
    fx0, fy0, fx1, fy1 = fig_box
    fw, fh = fx1 - fx0, fy1 - fy0
    canvas = Image.new("RGBA", size, BLACK + (255,))

    # fire glow from below + smoke
    glow = Image.new("L", size, 0)
    ImageDraw.Draw(glow).ellipse([-W * 0.3, H * 0.62, W * 1.3, H * 1.4], fill=255)
    glow = glow.filter(ImageFilter.GaussianBlur(170)).point(lambda v: int(v * 0.5))
    canvas.paste(Image.new("RGBA", size, (150, 22, 30, 255)), (0, 0), glow)
    rnd = random.Random(5)
    smoke = Image.new("L", (W // 8, H // 8), 0)
    sd = ImageDraw.Draw(smoke)
    for _ in range(60):
        x, y, r = rnd.uniform(0, W / 8), rnd.uniform(H / 16, H / 8), rnd.uniform(4, 16)
        sd.ellipse([x - r, y - r, x + r, y + r], fill=rnd.randrange(10, 40))
    smoke = smoke.resize(size).filter(ImageFilter.GaussianBlur(40))
    canvas.paste(Image.new("RGBA", size, (90, 70, 75, 255)), (0, 0), smoke)

    # back light: soft halo behind the hood
    halo = Image.new("L", size, 0)
    cx = (fx0 + fx1) / 2
    ImageDraw.Draw(halo).ellipse([cx - fw * 0.42, fy0 - fh * 0.05, cx + fw * 0.42, fy0 + fh * 0.62], fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(110)).point(lambda v: int(v * 0.55))
    canvas.paste(Image.new("RGBA", size, (170, 26, 38, 255)), (0, 0), halo)

    # body: hood + cloak outline
    outline = [(0.50, 0.00), (0.60, 0.02), (0.68, 0.08), (0.73, 0.18), (0.76, 0.30), (0.77, 0.42), (0.80, 0.50),
               (0.90, 0.56), (0.97, 0.66), (1.0, 0.80), (1.0, 1.05), (0.0, 1.05), (0.0, 0.80), (0.03, 0.66),
               (0.10, 0.56), (0.20, 0.50), (0.23, 0.42), (0.24, 0.30), (0.27, 0.18), (0.32, 0.08), (0.40, 0.02)]
    body = Image.new("L", size, 0)
    ImageDraw.Draw(body).polygon(_pts(fig_box, outline), fill=255)
    body = _smooth(body, fw * 0.02)

    # cloth: grey, lit from the top-left and from the fire below
    cloth = Image.new("RGBA", size, (50, 50, 54, 255))
    shade = Image.linear_gradient("L").resize(size).point(lambda v: int(150 * (v / 255)))
    cloth.paste(Image.new("RGBA", size, (18, 18, 20, 255)), (0, 0), shade)
    hl = Image.new("L", size, 0)
    ImageDraw.Draw(hl).ellipse([fx0 + fw * 0.15, fy0 - fh * 0.05, fx0 + fw * 0.6, fy0 + fh * 0.5], fill=255)
    cloth.paste(Image.new("RGBA", size, (92, 92, 98, 255)), (0, 0),
                hl.filter(ImageFilter.GaussianBlur(fw * 0.12)).point(lambda v: int(v * 0.6)))

    # folds: dark sweeping strokes
    folds = Image.new("L", size, 0)
    fd = ImageDraw.Draw(folds)
    strokes = [  # (points, width factor): a closed cloak with deep drapes
        ([(0.30, 0.10), (0.27, 0.26), (0.28, 0.42), (0.33, 0.52)], 1.0),       # hood sides
        ([(0.70, 0.10), (0.73, 0.26), (0.72, 0.42), (0.67, 0.52)], 1.0),
        ([(0.33, 0.53), (0.42, 0.60), (0.50, 0.66)], 0.9),                      # hood drape (V)
        ([(0.67, 0.53), (0.58, 0.60), (0.50, 0.66)], 0.9),
        ([(0.50, 0.66), (0.49, 0.80), (0.51, 1.0)], 1.4),                       # cloak opening
        ([(0.40, 0.62), (0.36, 0.78), (0.37, 1.0)], 0.8),
        ([(0.60, 0.62), (0.64, 0.78), (0.63, 1.0)], 0.8),
        ([(0.22, 0.58), (0.18, 0.76), (0.20, 1.0)], 1.0),
        ([(0.78, 0.58), (0.82, 0.76), (0.80, 1.0)], 1.0),
        ([(0.10, 0.66), (0.08, 0.85)], 0.6),
        ([(0.90, 0.66), (0.92, 0.85)], 0.6),
        ([(0.29, 0.66), (0.27, 0.90)], 0.5),
        ([(0.71, 0.66), (0.73, 0.90)], 0.5),
    ]
    for st, wf in strokes:
        fd.line(_pts(fig_box, st), fill=255, width=max(4, int(fw * 0.016 * wf)), joint="curve")
    folds = folds.filter(ImageFilter.GaussianBlur(fw * 0.008))
    cloth.paste(Image.new("RGBA", size, (8, 8, 10, 255)), (0, 0), folds.point(lambda v: int(v * 0.85)))
    # thin light edges beside the folds
    edges = ImageChops.subtract(folds.filter(ImageFilter.MaxFilter(9)), folds.filter(ImageFilter.MaxFilter(3)))
    cloth.paste(Image.new("RGBA", size, (120, 120, 126, 255)), (0, 0),
                ImageChops.multiply(edges, hl.filter(ImageFilter.GaussianBlur(fw * 0.2))).point(lambda v: int(v * 0.5)))

    # red underlight on the bottom of the cloak
    under = Image.linear_gradient("L").resize(size).point(
        lambda v: int(200 * max(0.0, (v / 255 * H - (fy0 + fh * 0.6)) / (fh * 0.45)) ** 1.6) if v / 255 * H > fy0 + fh * 0.6 else 0)
    cloth.paste(Image.new("RGBA", size, (190, 40, 45, 255)), (0, 0), under)
    fade = Image.new("L", (1, H))
    for yy in range(H):
        t = (yy - (fy1 - fh * 0.32)) / (fh * 0.32)
        fade.putpixel((0, yy), int(255 * (1 - max(0.0, min(1.0, t)) ** 0.9)))
    fade = fade.resize(size)
    canvas.paste(cloth, (0, 0), ImageChops.multiply(body, fade))

    # rim light around the silhouette, fading out with the cloak
    rim = ImageChops.subtract(body.filter(ImageFilter.MaxFilter(5)), body).filter(ImageFilter.GaussianBlur(1.6))
    canvas.paste(Image.new("RGBA", size, (255, 80, 90, 255)), (0, 0),
                 ImageChops.multiply(rim.filter(ImageFilter.MaxFilter(3)), fade).point(lambda v: int(v * 0.85)))

    # the void inside the hood
    void = [(0.50, 0.11), (0.60, 0.16), (0.655, 0.27), (0.66, 0.38), (0.61, 0.47), (0.50, 0.52), (0.39, 0.47),
            (0.34, 0.38), (0.345, 0.27), (0.40, 0.16)]
    vm = Image.new("L", size, 0)
    ImageDraw.Draw(vm).polygon(_pts(fig_box, void), fill=255)
    vm = _smooth(vm, fw * 0.03)
    inner = ImageChops.subtract(vm.filter(ImageFilter.MaxFilter(13)), vm).filter(ImageFilter.GaussianBlur(5))
    canvas.paste(Image.new("RGBA", size, (30, 30, 34, 255)), (0, 0), inner)
    canvas.paste(Image.new("RGBA", size, (2, 2, 3, 255)), (0, 0), vm)

    # eyes: brushed red slits with a glow
    SS = 3  # draw the eyes supersampled, then scale down, for smooth brush edges
    eyes = Image.new("L", (W * SS, H * SS), 0)
    ed = ImageDraw.Draw(eyes)
    rnd_e = random.Random(3)
    for ex, tilt in ((0.435, 1), (0.565, -1)):
        # one tapered slash, inner end lower (a frown), pointed at both ends
        pts = []
        n = 24
        for i in range(n + 1):
            t = i / n
            x = ex - 0.05 + 0.10 * t
            yc = 0.335 + tilt * 0.013 * (t - 0.5) * 2
            th = 0.016 * (1 - abs(2 * t - 1) ** 2.2)
            pts.append((x, yc - th))
        for i in range(n, -1, -1):
            t = i / n
            x = ex - 0.05 + 0.10 * t
            yc = 0.335 + tilt * 0.013 * (t - 0.5) * 2
            th = 0.012 * (1 - abs(2 * t - 1) ** 2.2)
            pts.append((x, yc + th))
        ed.polygon([(px * SS, py * SS) for px, py in _pts(fig_box, pts)], fill=255)
        # thin brush streaks trailing past the ends
        for k in range(4):
            off = rnd_e.uniform(-0.008, 0.008)
            x0p = ex - 0.06 + rnd_e.uniform(0, 0.02)
            x1p = ex + 0.06 - rnd_e.uniform(0, 0.02)
            lift = tilt * 0.013
            ed.line([(px * SS, py * SS) for px, py in
                     _pts(fig_box, [(x0p, 0.335 + off - lift), (x1p, 0.335 + off + lift)])],
                    fill=rnd_e.randrange(120, 220), width=max(2, int(fh * 0.0022)) * SS)
    eyes = eyes.resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.8))
    glow_e = eyes.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(fw * 0.05))
    canvas.paste(Image.new("RGBA", size, (230, 20, 35, 255)), (0, 0), glow_e.point(lambda v: min(255, v * 2)))
    canvas.paste(Image.new("RGBA", size, (215, 25, 35, 255)), (0, 0), eyes)
    canvas.paste(Image.new("RGBA", size, (255, 120, 110, 255)), (0, 0),
                 eyes.filter(ImageFilter.MinFilter(3)).point(lambda v: int(v * 0.45)))

    # embers rising from the bottom (the rebirth)
    emb = Image.new("RGBA", size, (0, 0, 0, 0))
    em = ImageDraw.Draw(emb)
    rnd = random.Random(21)
    for _ in range(140):
        y = H - (rnd.random() ** 1.8) * H * 0.75
        x = rnd.uniform(0, W)
        r = rnd.choice([1.2, 1.5, 2, 2.5, 3, 4])
        a = int(255 * (0.35 + 0.65 * (y / H)))
        col = rnd.choice([(255, 120, 50), (255, 80, 50), (255, 170, 90), (235, 50, 50)])
        em.ellipse([x - r, y - r * 1.6, x + r, y + r * 1.6], fill=col + (a,))
    canvas.alpha_composite(emb.filter(ImageFilter.GaussianBlur(3)))
    canvas.alpha_composite(emb.filter(ImageFilter.GaussianBlur(0.5)))

    # vignette
    vig = Image.new("L", size, 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.35, -H * 0.2, W * 1.35, H * 1.15], fill=255)
    vig = ImageChops.invert(vig.filter(ImageFilter.GaussianBlur(160))).point(lambda v: int(v * 0.75))
    canvas.paste(Image.new("RGBA", size, (0, 0, 0, 255)), (0, 0), vig)
    return canvas


def _title_word(canvas, cx, y, word, size, tracking):
    """Big letter-spaced word, white over a red offset shadow, cut by two thin slices."""
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f = font(size)
    off = max(4, size // 22)
    draw_tracked(d, cx + off, y + off, word, f, (150, 18, 28, 255), tracking)
    draw_tracked(d, cx, y, word, f, WHITE + (255,), tracking)
    bb = f.getbbox(word)
    top, h = y + bb[1], bb[3] - bb[1]
    cut = ImageDraw.Draw(layer)
    for t in (0.38, 0.66):
        yy = top + h * t
        cut.polygon([(0, yy), (canvas.width, yy - h * 0.06), (canvas.width, yy - h * 0.06 + max(3, size // 40)),
                     (0, yy + max(3, size // 40))], fill=(0, 0, 0, 0))
    canvas.alpha_composite(layer)
    return top + h


def render_hooded_post(spec, path):
    W, H = POST_SIZE
    cx = W // 2
    canvas = _hooded_stage(POST_SIZE, (cx - 330, 175, cx + 330, 935))
    d = ImageDraw.Draw(canvas)
    _header(d, cx, 64, spec)
    y = _title_word(canvas, cx, 940, spec.get("title_word", "UNKNOWN"), 138, 18)
    d = ImageDraw.Draw(canvas)
    centered(d, cx, y + 26, spec["headline_italic"], serif(52, "Regular", italic=True), (255, 196, 180))
    _footer(d, cx, y + 120, spec["footer"], W)
    draw_tracked(d, cx, H - 46, config.SITE_DISPLAY.upper(), font(18, False), WHITE + (130,), 6)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def render_hooded_story(spec, path):
    W, H = TALL_SIZE
    cx = W // 2
    canvas = _hooded_stage(TALL_SIZE, (cx - 380, 330, cx + 380, 1180))
    d = ImageDraw.Draw(canvas)
    _header(d, cx, 170, spec, 1.15)
    y = _title_word(canvas, cx, 1150, spec.get("title_word", "UNKNOWN"), 138, 18)
    d = ImageDraw.Draw(canvas)
    centered(d, cx, y + 26, spec["headline_italic"], serif(54, "Regular", italic=True), (255, 196, 180))
    y += 110
    if spec.get("fields"):
        y = _fields(d, cx, y + 10, spec["fields"], W) + 6
    _footer(d, cx, y + 20, spec["footer"], W)
    if spec.get("story_cta_sub"):
        centered(d, cx, y + 96, spec["story_cta_sub"] + "  ↓", serif(34, "Regular", italic=True), WHITE + (200,))
    canvas.convert("RGB").save(path, "JPEG", quality=94)


# ---------------------------------------------------------------- Readers Fusion article-graphic layout
RF_MAROON = (38, 10, 14)
RF_RED = (206, 32, 48)
RF_CREAM = (238, 224, 196)
RF_YELLOW = (255, 206, 62)
RF_ICON = os.path.join(os.path.dirname(FONTS), "rf-icon.png")


def rf_badge(canvas, x, y, h):
    """White rounded badge: RF circle + ReadersFusion + tagline, as on the site's graphics."""
    d = ImageDraw.Draw(canvas)
    nf, tf = font(int(h * 0.36)), serif(int(h * 0.22), "Regular", italic=True)
    name, tag = "ReadersFusion", "news, polls and fan favourites"
    tw = max(d.textlength(name, font=nf), d.textlength(tag, font=tf))
    w = int(h * 1.05 + tw + h * 0.3)
    d.rounded_rectangle([x, y, x + w, y + h], radius=int(h * 0.22), fill=(255, 255, 255), outline=(225, 215, 200),
                        width=2)
    icon = Image.open(RF_ICON).convert("RGBA").resize((int(h * 0.84), int(h * 0.84)), Image.LANCZOS)
    canvas.alpha_composite(icon, (int(x + h * 0.1), int(y + h * 0.08)))
    tx = x + h * 1.02
    d.text((tx, y + h * 0.12), name, font=nf, fill=(140, 16, 28))
    d.text((tx, y + h * 0.58), tag, font=tf, fill=(110, 60, 60))
    return w


def rf_pill(d, x, y, text, size, h=None):
    f = font(size)
    w = d.textlength(text, font=f) + size * 1.4
    h = h or int(size * 1.9)
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=(255, 255, 255))
    bb = f.getbbox(text)
    d.text((x + size * 0.7, y + (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=(140, 16, 28))
    return w, h


def rf_stamp(canvas, cx, cy, text, size, angle=-8):
    """Red rubber stamp, slightly worn, rotated: like the site's OUT stamps."""
    f = font(size)
    tmp = ImageDraw.Draw(Image.new("L", (1, 1)))
    tw = tmp.textlength(text, font=f)
    bb = f.getbbox(text)
    th = bb[3] - bb[1]
    pad_x, pad_y, bw = size * 0.45, size * 0.28, max(5, size // 11)
    W, H = int(tw + pad_x * 2 + bw * 2), int(th + pad_y * 2 + bw * 2)
    m = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(m)
    md.rounded_rectangle([bw / 2, bw / 2, W - bw / 2, H - bw / 2], radius=size // 6, outline=255, width=bw)
    md.text((bw + pad_x, bw + pad_y - bb[1]), text, font=f, fill=255)
    rnd = random.Random(9)
    wear = Image.new("L", (W, H), 255)
    wd = ImageDraw.Draw(wear)
    for _ in range(W * H // 260):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.6, 2.4)
        wd.ellipse([x - r, y - r, x + r, y + r], fill=rnd.randrange(0, 140))
    m = ImageChops.multiply(m, wear).rotate(angle, expand=True, resample=Image.BICUBIC)
    layer = Image.new("RGBA", m.size, (226, 36, 48, 255))
    canvas.paste(layer, (int(cx - m.width / 2), int(cy - m.height / 2)), m.point(lambda v: int(v * 0.92)))


def _rf_panel(canvas, top, spec, scale=1.0):
    W, H = canvas.size
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, top, W, H], fill=RF_MAROON)
    d.rectangle([0, top, W, top + int(10 * scale)], fill=RF_RED)
    x = int(60 * scale)
    y = top + int(38 * scale)
    d.text((x, y), spec["rf_kicker"].upper(), font=font(int(30 * scale)), fill=RF_CREAM)
    y += int(58 * scale)
    l1, l2 = spec["rf_headline"]
    hs = int(88 * scale)
    f = font(hs)
    while max(d.textlength(l1, font=f), d.textlength(l2, font=f)) > W - 2 * x and hs > 40:
        hs -= 2
        f = font(hs)
    d.text((x, y), l1.upper(), font=f, fill=(255, 255, 255))
    y += int(hs * 1.08)
    d.text((x, y), l2.upper(), font=f, fill=RF_YELLOW)
    return y + int(hs * 1.25)


def render_rf_post(spec, path):
    W, H = POST_SIZE
    cx = W // 2
    canvas = _hooded_stage(POST_SIZE, (cx - 560, 30, cx + 560, 1230))
    rf_stamp(canvas, cx, 735, spec.get("stamp", "WILD CARD"), 64, -7)
    top = 840 if spec.get("comment_line") else 880
    y = _rf_panel(canvas, top, spec) + 12
    d = ImageDraw.Draw(canvas)
    if spec.get("comment_line"):
        y -= 8
        d.text((60, y), spec["comment_line"] + "  ↓", font=font(36, False), fill=RF_CREAM)
        y += 82
    pw, ph = rf_pill(d, 60, y, spec["footer"].upper(), 28)
    bh = 92
    # badge, right-aligned
    probe = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    nf, tf = font(int(bh * 0.36)), serif(int(bh * 0.22), "Regular", italic=True)
    w = int(bh * 1.05 + max(probe.textlength("ReadersFusion", font=nf),
                           probe.textlength("news, polls and fan favourites", font=tf)) + bh * 0.3)
    rf_badge(canvas, W - 60 - w, int(y + ph / 2 - bh / 2), bh)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def render_rf_story(spec, path):
    W, H = TALL_SIZE
    cx = W // 2
    canvas = _hooded_stage(TALL_SIZE, (cx - 640, 150, cx + 640, 1560))
    rf_stamp(canvas, cx, 1000, spec.get("stamp", "WILD CARD"), 78, -7)
    rf_badge(canvas, 60, 140, 96)
    y = _rf_panel(canvas, 1110, spec, 1.08) + 14
    d = ImageDraw.Draw(canvas)
    pw, ph = rf_pill(d, 64, y, spec["footer"].upper(), 32)
    if spec.get("story_cta_sub"):
        d.text((64 + pw + 28, y + ph / 2 - 22), spec["story_cta_sub"] + "  ↓", font=font(34, False), fill=RF_CREAM)
    # the rest of the maroon panel stays empty for the question sticker
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "mystery-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    if spec.get("layout") == "rf":
        render_rf_post(spec, os.path.join(out, "post.jpg"))
        render_rf_story(spec, os.path.join(out, "story.jpg"))
    elif spec.get("figure") == "hooded":
        render_hooded_post(spec, os.path.join(out, "post.jpg"))
        render_hooded_story(spec, os.path.join(out, "story.jpg"))
    else:
        render_post(spec, os.path.join(out, "post.jpg"))
        render_story(spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
