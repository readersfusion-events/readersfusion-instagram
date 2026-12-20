"""Finale-night card (16:9 for X, or 4:5): stage beams and sparkles, a glowing gold trophy, finalists in lit
rings, a big question, a LIVE badge and the house red footer bar.

Spec (JSON):
{
  "slug": "...",
  "kicker": "BIGG BOSS 20 · GRAND FINALE",
  "title": ["WHO WINS", "TONIGHT?"],
  "finalists": [{"name": "Yung DSA", "url": "...", "crop": [l,t,r,b]}, ...],
  "footer": "LIVE UPDATES ALL NIGHT",
  "size": [1200, 675]
}
Usage: python -m autopost.finalecard <spec.json> [out_dir]  ->  card.jpg
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from . import config
from .creatives import PRIMARY, brand_mark, cover, font, load_image

GOLD = (255, 200, 70)
GOLD_D = (190, 120, 20)
WHITE = (255, 255, 255)
BG = (14, 8, 26)


def _stage(W, H):
    c = Image.new("RGBA", (W, H), BG + (255,))
    for x0, col in ((-0.05, (150, 60, 255)), (0.5, (255, 190, 80)), (1.05, (255, 60, 120))):
        beam = Image.new("L", (W, H), 0)
        bx = W * x0
        ImageDraw.Draw(beam).polygon([(bx - 30, -10), (bx + 30, -10), (W / 2 + (bx - W / 2) * 0.25 + 260, H),
                                      (W / 2 + (bx - W / 2) * 0.25 - 260, H)], fill=255)
        beam = beam.filter(ImageFilter.GaussianBlur(50))
        fall = Image.linear_gradient("L").resize((W, H)).point(lambda v: int(110 * (1 - v / 255) ** 1.1))
        c.paste(Image.new("RGBA", (W, H), col + (255,)), (0, 0), ImageChops.multiply(beam, fall))
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W / 2 - 260, H * 0.18, W / 2 + 260, H * 0.78], fill=255)
    c.paste(Image.new("RGBA", (W, H), (255, 170, 60, 255)), (0, 0), glow.filter(ImageFilter.GaussianBlur(110)).point(lambda v: int(v * 0.45)))
    rnd = random.Random(31)
    d = ImageDraw.Draw(c)
    for _ in range(90):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H * 0.85), rnd.choice([1, 1.5, 2, 2.5])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 235, 190, rnd.randrange(80, 220)))
    for _ in range(10):
        x, y, s = rnd.uniform(20, W - 20), rnd.uniform(20, H * 0.8), rnd.uniform(5, 11)
        d.polygon([(x, y - s * 2), (x + s * .4, y - s * .4), (x + s * 2, y), (x + s * .4, y + s * .4), (x, y + s * 2),
                   (x - s * .4, y + s * .4), (x - s * 2, y), (x - s * .4, y - s * .4)], fill=(255, 240, 210, 200))
    return c


def _trophy(c, cx, top, h):
    """Gold cup trophy with handles, stem and base, plus glow."""
    W, H = c.size
    t = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(t)
    w = h * 0.62
    cup_h = h * 0.48
    # handles
    for s in (-1, 1):
        hx = cx + s * w * 0.48
        d.ellipse([hx - w * 0.22, top + cup_h * 0.08, hx + w * 0.22, top + cup_h * 0.62], outline=GOLD, width=int(h * 0.045))
    # cup
    d.chord([cx - w / 2, top - cup_h * 0.9, cx + w / 2, top + cup_h], 0, 180, fill=GOLD)
    d.rectangle([cx - w / 2, top, cx + w / 2, top + cup_h * 0.05], fill=GOLD)
    d.ellipse([cx - w / 2, top - h * 0.05, cx + w / 2, top + h * 0.06], fill=(255, 226, 130))
    # stem, knob, base
    d.polygon([(cx - w * 0.07, top + cup_h * 0.95), (cx + w * 0.07, top + cup_h * 0.95),
               (cx + w * 0.11, top + h * 0.78), (cx - w * 0.11, top + h * 0.78)], fill=GOLD_D)
    d.ellipse([cx - w * 0.13, top + h * 0.62, cx + w * 0.13, top + h * 0.7], fill=GOLD)
    d.rounded_rectangle([cx - w * 0.36, top + h * 0.78, cx + w * 0.36, top + h * 0.88], radius=6, fill=GOLD)
    d.rounded_rectangle([cx - w * 0.44, top + h * 0.88, cx + w * 0.44, top + h], radius=8, fill=GOLD_D)
    # shine
    d.line([(cx - w * 0.28, top + cup_h * 0.12), (cx - w * 0.2, top + cup_h * 0.7)], fill=(255, 246, 210), width=int(h * 0.03))
    c.alpha_composite(t.filter(ImageFilter.GaussianBlur(22)))
    c.alpha_composite(t)


def _face(f, d):
    if not f.get("url"):  # no photo on the site: monogram disc
        im = Image.new("RGBA", (d, d), (0, 0, 0, 0))
        md = ImageDraw.Draw(im)
        md.ellipse([0, 0, d - 1, d - 1], fill=(60, 30, 70))
        mf = font(int(d * 0.38))
        t = f.get("initials", f["name"][:2].upper())
        bb = mf.getbbox(t)
        md.text((d / 2 - (bb[0] + bb[2]) / 2, d / 2 - (bb[1] + bb[3]) / 2), t, font=mf, fill=GOLD)
        return im
    im = load_image(f["url"]).convert("RGB")
    if f.get("crop"):
        l, t, r, b = f["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    im = cover(im, (d, d), f.get("focus", 0.35)).convert("RGBA")
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    im.putalpha(m)
    return im


def render(spec, path):
    W, H = spec.get("size", [1200, 675])
    c = _stage(W, H)
    footer_h = int(H * 0.1)
    brand_mark(c, (36, 28), 26)
    d = ImageDraw.Draw(c)
    # LIVE badge top-right
    lf = font(24)
    lt = "LIVE"
    lw = d.textlength(lt, font=lf) + 64
    d.rounded_rectangle([W - 36 - lw, 26, W - 36, 70], radius=22, fill=PRIMARY)
    d.ellipse([W - 36 - lw + 18, 40, W - 36 - lw + 34, 56], fill=WHITE)
    d.text((W - 36 - lw + 44, 33), lt, font=lf, fill=WHITE)
    # kicker + title
    kf = font(26)
    kt = spec["kicker"].upper()
    d.text((W / 2 - d.textlength(kt, font=kf) / 2, 30), kt, font=kf, fill=GOLD)
    l1, l2 = spec["title"]
    tf = font(int(H * 0.15))
    y = int(H * 0.11)
    for ln, col in ((l1, WHITE), (l2, GOLD)):
        tw = d.textlength(ln, font=tf)
        d.text((W / 2 - tw / 2 + 4, y + 5), ln, font=tf, fill=(40, 10, 30))
        d.text((W / 2 - tw / 2, y), ln, font=tf, fill=col, stroke_width=3, stroke_fill=(60, 20, 40))
        y += int(tf.size * 1.02)
    # trophy in the middle, faces either side
    th = int(H * 0.34)
    ty = H - footer_h - th - int(H * 0.08)
    fins = spec["finalists"]
    fd = int(H * 0.18)
    cy = H - footer_h - int(H * 0.07) - fd
    # finalists either side of the trophy, the whole group centred on the frame
    gap_c = th * 0.42
    left = fins[: (len(fins) + 1) // 2]
    right = fins[(len(fins) + 1) // 2:]
    step = fd + 22
    group_w = len(left) * step + 2 * gap_c + len(right) * step - 22
    gx = W / 2 - group_w / 2
    pos = [(gx + i * step, f) for i, f in enumerate(left)]
    trophy_cx = gx + len(left) * step + gap_c - 11
    pos += [(trophy_cx + gap_c - 11 + i * step, f) for i, f in enumerate(right)]
    _trophy(c, trophy_cx, ty, th)
    d = ImageDraw.Draw(c)
    for x, f in pos:
        x = int(x)
        ring = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([x - 8, cy - 8, x + fd + 8, cy + fd + 8], outline=GOLD + (255,), width=6)
        c.alpha_composite(ring.filter(ImageFilter.GaussianBlur(8)))
        c.alpha_composite(ring)
        c.alpha_composite(_face(f, fd), (x, cy))
        d = ImageDraw.Draw(c)
        nf = font(22)
        d.text((x + fd / 2 - d.textlength(f["name"], font=nf) / 2, cy + fd + 12), f["name"], font=nf, fill=WHITE,
               stroke_width=2, stroke_fill=BG)
    # footer bar
    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(int(footer_h * 0.36)), font(int(footer_h * 0.36), False)
    d.text((36, H - footer_h + footer_h * 0.3), spec["footer"].upper(), font=fb, fill=WHITE)
    d.text((W - 36 - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + footer_h * 0.3), config.SITE_DISPLAY,
           font=fr, fill=WHITE)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "finale-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render(spec, os.path.join(out, "card.jpg"))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
