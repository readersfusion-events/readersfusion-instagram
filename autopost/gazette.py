"""Period 'society page' post: aged newspaper with a fictional masthead, a gossip headline, an empty ornate cameo
frame for the person who is missing, a short column, and the ReadersFusion badge.

Spec (JSON):
{
  "slug": "...",
  "masthead": "The Gilded Gazette",
  "dateline": "SUNDAY, DECEMBER 20 · THE FINALE · 9 P.M. ON HBO",
  "headline": "MISS BROOK NOWHERE TO BE SEEN",
  "deck": "HBO released 34 photographs from the finale. Not one shows Marian.",
  "cameo_caption": "Miss Marian Brook · not pictured",
  "column_head": "IS THE SECRET OUT?",
  "column": ["...", "..."],
  "pill": "THE FULL REPORT · LINK IN BIO",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.gazette <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import POST_SIZE, font
from .mystery import draw_tracked, rf_badge, rf_pill, serif

W, H = POST_SIZE
PAPER = (241, 230, 206)
INK = (34, 26, 20)
SEPIA = (120, 84, 48)
GOLD = (176, 132, 52)


def _paper():
    c = Image.new("RGB", POST_SIZE, PAPER)
    rnd = random.Random(4)
    # fibres and speckles
    noise = Image.new("L", (W // 2, H // 2))
    noise.putdata([rnd.randrange(0, 255) for _ in range(noise.width * noise.height)])
    noise = noise.resize(POST_SIZE).filter(ImageFilter.GaussianBlur(1.2))
    c.paste(Image.new("RGB", POST_SIZE, (200, 182, 150)), (0, 0), noise.point(lambda v: int(max(0, v - 150) * 0.5)))
    d = ImageDraw.Draw(c)
    for _ in range(160):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.uniform(0.6, 2.2)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(150, 120, 90))
    # aged edges
    vig = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(vig).rectangle([60, 60, W - 60, H - 60], fill=255)
    vig = Image.eval(vig.filter(ImageFilter.GaussianBlur(90)), lambda v: 255 - v)
    c.paste(Image.new("RGB", POST_SIZE, (150, 110, 60)), (0, 0), vig.point(lambda v: int(v * 0.55)))
    return c.convert("RGBA")


def _rule(d, y, x0=60, x1=W - 60, double=True):
    d.line([(x0, y), (x1, y)], fill=INK, width=3)
    if double:
        d.line([(x0, y + 8), (x1, y + 8)], fill=INK, width=1)


def _centered(d, y, text, f, fill):
    d.text((W / 2 - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)


def _wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w_ in text.split():
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    return lines + [cur]


def _cameo(c, cx, cy, rx, ry):
    """Ornate empty oval frame with a big italic question mark."""
    d = ImageDraw.Draw(c)
    # outer beaded ring
    for k in range(72):
        a = 2 * math.pi * k / 72
        x, y = cx + (rx + 22) * math.cos(a), cy + (ry + 22) * math.sin(a)
        d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=GOLD)
    d.ellipse([cx - rx - 12, cy - ry - 12, cx + rx + 12, cy + ry + 12], outline=GOLD, width=10)
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(58, 44, 34))
    d.ellipse([cx - rx + 10, cy - ry + 10, cx + rx - 10, cy + ry - 10], outline=(150, 112, 60), width=2)
    # inner shadow
    sh = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(sh).ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=255)
    inner = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(inner).ellipse([cx - rx + 30, cy - ry + 30, cx + rx - 30, cy + ry - 30], fill=255)
    ring = Image.eval(inner.filter(ImageFilter.GaussianBlur(30)), lambda v: 255 - v)
    from PIL import ImageChops
    c.paste(Image.new("RGBA", POST_SIZE, (20, 14, 10, 255)), (0, 0), ImageChops.multiply(sh, ring).point(lambda v: int(v * 0.6)))
    d = ImageDraw.Draw(c)
    qf = serif(int(ry * 1.25), "Regular", italic=True)
    bb = qf.getbbox("?")
    d.text((cx - (bb[0] + bb[2]) / 2, cy - (bb[1] + bb[3]) / 2), "?", font=qf, fill=(226, 196, 130))
    # bow / knot on top
    d.polygon([(cx, cy - ry - 30), (cx - 46, cy - ry - 58), (cx - 46, cy - ry - 4)], fill=GOLD)
    d.polygon([(cx, cy - ry - 30), (cx + 46, cy - ry - 58), (cx + 46, cy - ry - 4)], fill=GOLD)
    d.ellipse([cx - 12, cy - ry - 42, cx + 12, cy - ry - 18], fill=(150, 108, 40))


def render_post(spec, path):
    c = _paper()
    d = ImageDraw.Draw(c)
    # masthead
    draw_tracked(d, W / 2, 64, spec.get("edition", "SOCIETY EDITION · 61ST STREET").upper(), font(20, False), SEPIA, 6)
    mf = serif(104, "Black")
    _centered(d, 92, spec["masthead"], mf, INK)
    _rule(d, 222)
    draw_tracked(d, W / 2, 240, spec["dateline"].upper(), font(20), INK, 3)
    _rule(d, 276, double=False)
    # headline
    y = 300
    hf = serif(84, "Black")
    for ln in _wrap(d, spec["headline"].upper(), hf, W - 130):
        _centered(d, y, ln, hf, INK)
        y += 90
    df = serif(38, "Regular", italic=True)
    for ln in _wrap(d, spec["deck"], df, W - 170):
        _centered(d, y + 8, ln, df, SEPIA)
        y += 48
    y += 34
    _rule(d, y, double=False)
    # cameo (left) + column (right)
    top = y + 36
    cx, cy, rx, ry = 270, top + 200, 132, 172
    _cameo(c, cx, cy, rx, ry)
    d = ImageDraw.Draw(c)
    capf = serif(26, "Regular", italic=True)
    cap = spec["cameo_caption"]
    d.text((cx - d.textlength(cap, font=capf) / 2, cy + ry + 34), cap, font=capf, fill=INK)
    d.line([(510, top + 6), (510, top + 440)], fill=INK, width=1)
    x = 540
    d.text((x, top + 10), spec["column_head"].upper(), font=serif(40, "Black"), fill=INK)
    yy = top + 72
    bf = serif(30, "Regular")
    for para in spec["column"]:
        for ln in _wrap(d, para, bf, W - 70 - x):
            d.text((x, yy), ln, font=bf, fill=INK)
            yy += 40
        yy += 16
    # footer
    _rule(d, H - 150)
    bh = 76
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 25)
    by = H - 124
    d.rounded_rectangle([60, by + (bh - ph) / 2, 60 + pw, by + (bh - ph) / 2 + ph], radius=ph // 2, fill=INK)
    ff = font(25)
    bb = ff.getbbox(spec["pill"].upper())
    d.text((60 + 25 * 0.7, by + (bh - ph) / 2 + (ph - (bb[3] - bb[1])) / 2 - bb[1]), spec["pill"].upper(), font=ff, fill=PAPER)
    rf_badge(c, W - 60 - bw, by, bh)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "gazette-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
