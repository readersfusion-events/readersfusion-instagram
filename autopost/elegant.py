"""Elegant story: black and gold, serif type, a framed photo grid (3 + 2), one teaser line, link-sticker space.

Spec (JSON):
{
  "slug": "the-voice-winner-prize",
  "kicker": "THE VOICE · SEASON 30 · FINALE TONIGHT",
  "title": "What the winner gets", "title_italic": "$100,000 is only the beginning",
  "people": [{"image": 1, "name": "Joe Henley", "tag": "TEAM RILEY"}, ...],
  "teaser": "The cash. The record deal. And a brand-new prize.",
  "cta": "See everything the winner gets", "cta_sub": "Tap the link below",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.elegant <article-url> <spec.json> [out_dir]
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

from . import config
from .creatives import TALL_SIZE, article_image, cover, font
from .feed import fetch_by_url
from .mystery import centered, draw_tracked, rf_badge, serif

BG = (12, 13, 20)
GOLD = (214, 178, 108)
IVORY = (240, 232, 214)


def _tile(canvas, img, box, name, tag, focus=0.25):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    canvas.paste(cover(img, (w, h), focus), (x0, y0))
    d = ImageDraw.Draw(canvas)
    d.rectangle([x0 - 6, y0 - 6, x1 + 5, y1 + 5], outline=GOLD + (200,), width=2)
    cx = (x0 + x1) // 2
    centered(d, cx, y1 + 18, name, serif(34, "Regular"), IVORY)
    draw_tracked(d, cx, y1 + 64, tag.upper(), font(17), GOLD, 4)


def render_story(a, spec, path):
    W, H = TALL_SIZE
    canvas = Image.new("RGBA", TALL_SIZE, BG + (255,))
    glow = Image.new("L", TALL_SIZE, 0)
    ImageDraw.Draw(glow).ellipse([-200, -500, W + 200, 900], fill=255)
    canvas.paste(Image.new("RGBA", TALL_SIZE, (48, 34, 70, 255)), (0, 0),
                 glow.filter(ImageFilter.GaussianBlur(200)).point(lambda v: int(v * 0.6)))
    d = ImageDraw.Draw(canvas)
    cx = W // 2

    top = 0
    if spec.get("rf_badge", True):  # ReadersFusion badge, centred, as on the site graphics
        bh = 80
        bw = rf_badge(Image.new("RGBA", (W, 200)), 0, 0, bh)
        rf_badge(canvas, int(cx - bw / 2), 108, bh)
        top = 92
    d = ImageDraw.Draw(canvas)
    draw_tracked(d, cx, 130 + top, spec["kicker"].upper(), font(24), GOLD, 6)
    centered(d, cx, 176 + top, spec["title"], serif(92, "Regular"), IVORY)
    centered(d, cx, 292 + top, spec["title_italic"], serif(50, "Regular", italic=True), GOLD)
    d.line([(cx - 60, 384 + top), (cx + 60, 384 + top)], fill=GOLD, width=2)

    people = spec["people"]
    rows = [people[:3], people[3:]]
    tw, gap = 270, 28
    th = 262 if spec.get("cards") else 330
    y = 420 + top
    for row in rows:
        total = tw * len(row) + gap * (len(row) - 1)
        x = cx - total // 2
        for p in row:
            img = article_image(a, p["image"])
            if p.get("crop"):
                l, t, r, b = p["crop"]
                img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
            _tile(canvas, img, (x, y, x + tw, y + th), p["name"], p["tag"], p.get("focus", 0.22))
            x += tw + gap
        y += th + 104
    d = ImageDraw.Draw(canvas)

    if spec.get("cards"):
        # prize cards: some revealed, some kept as a surprise
        cards = spec["cards"]
        cw, ch, cg = 300, 150, 18
        x = cx - (cw * len(cards) + cg * (len(cards) - 1)) // 2
        for c in cards:
            secret = c.get("secret")
            d.rounded_rectangle([x, y, x + cw, y + ch], 18, fill=(28, 24, 36) if not secret else (44, 30, 20),
                                outline=GOLD, width=2)
            big = c["big"]
            bf = serif(64 if not secret else 84, "Bold")
            while d.textlength(big, font=bf) > cw - 30:
                bf = serif(bf.size - 4, "Bold")
            bb = bf.getbbox(big)
            d.text((x + cw / 2 - d.textlength(big, font=bf) / 2, y + 62 - (bb[1] + bb[3]) / 2), big, font=bf,
                   fill=GOLD if secret else IVORY)
            draw_tracked(d, x + cw / 2, y + 108, c["small"].upper(), font(18), GOLD if not secret else IVORY, 3)
            x += cw + cg
        y += ch + 36
    elif spec.get("teaser"):
        y += 4
        centered(d, cx, y, spec["teaser"], serif(40, "Regular", italic=True), IVORY)
        y += 96

    centered(d, cx, y, spec["cta"], font(44), (255, 255, 255))
    draw_tracked(d, cx, y + 64, spec.get("cta_sub", "Tap the link below").upper() + "  ↓", font(24), GOLD, 5)
    if y + 110 > H - 360:
        print(f"warning: text runs into the sticker zone (ends at {y + 110})")
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(url, spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    a = fetch_by_url(url, config.SITE_URL)
    if a is None:
        sys.exit("Article not found on the website.")
    out = os.path.join(out_dir, "elegant-" + re.sub(r"[^a-z0-9-]+", "-", spec["slug"]))
    os.makedirs(out, exist_ok=True)
    render_story(a, spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec.get("caption", "") + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
