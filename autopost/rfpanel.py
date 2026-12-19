"""Post in the site's article-graphic layout: photo grid on top, coloured divider, dark panel with a cream
kicker, a two-tone headline, a white pill and the ReadersFusion badge.

Spec (JSON):
{
  "slug": "...",
  "photos": [{"url": "...", "crop": [l, t, r, b], "focus": 0.3}, ...],   # 1-6, laid out in a grid
  "kicker": "INDIAN IDOL LEGENDS RETURN · SUNDAY, DEC 20",
  "headline": ["VOTING OPENS ONCE.", "4 HOURS. THAT'S IT."],
  "pill": "HOW TO VOTE · LINK IN BIO",
  "colors": {"panel": [22, 16, 40], "accent": [70, 205, 205], "line2": [70, 205, 205]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.rfpanel <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import os
import sys

from PIL import Image, ImageDraw

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import RF_CREAM, rf_badge, rf_pill


def _grid(canvas, photos, box, gap=6, cols=None):
    x0, y0, x1, y1 = box
    n = len(photos)
    cols = cols or (3 if n >= 5 else (2 if n >= 2 else 1))
    rows = (n + cols - 1) // cols
    cw = (x1 - x0 - gap * (cols - 1)) // cols
    ch = (y1 - y0 - gap * (rows - 1)) // rows
    for i, p in enumerate(photos):
        img = load_image(p["url"])
        if p.get("crop"):
            l, t, r, b = p["crop"]
            img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
        c, r_ = i % cols, i // cols
        canvas.paste(cover(img, (cw, ch), p.get("focus", 0.3)), (x0 + c * (cw + gap), y0 + r_ * (ch + gap)))


def render_post(spec, path):
    W, H = POST_SIZE
    col = spec.get("colors", {})
    panel = tuple(col.get("panel", (38, 10, 14)))
    accent = tuple(col.get("accent", (206, 32, 48)))
    line2 = tuple(col.get("line2", (255, 206, 62)))
    canvas = Image.new("RGBA", POST_SIZE, panel + (255,))
    top = spec.get("photo_height", 760)
    _grid(canvas, spec["photos"], (0, 0, W, top), cols=spec.get("cols"))
    d = ImageDraw.Draw(canvas)
    d.rectangle([0, top, W, top + 12], fill=accent)

    x, y = 60, top + 50
    d.text((x, y), spec["kicker"].upper(), font=font(30), fill=RF_CREAM)
    y += 60
    l1, l2 = spec["headline"]
    hs = 86
    f = font(hs)
    while max(d.textlength(l1, font=f), d.textlength(l2, font=f)) > W - 2 * x and hs > 40:
        hs -= 2
        f = font(hs)
    d.text((x, y), l1, font=f, fill=(255, 255, 255))
    y += int(hs * 1.1)
    d.text((x, y), l2, font=f, fill=line2)
    y += int(hs * 1.4)

    bh = 88
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    by = max(y, H - bh - 44)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 27)
    rf_pill(d, x, by + (bh - ph) / 2, spec["pill"].upper(), 27)
    rf_badge(canvas, W - x - bw, int(by), bh)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "rfpanel-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
