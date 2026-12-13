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


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "mystery-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    render_story(spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
