"""Split-screen news post: two people side by side, each with a one-line label, one headline.

Spec (JSON):
{
  "people": [{"url": "<image url>", "crop": [l, t, r, b], "name": "Tushar", "label": "1 WRONG GUESS"}, {...}],
  "kicker": "...", "hook": "...", "footer": "...",
  "story_sub": "...", "story_cta": "...",
  "caption": "...", "hashtags": ["..."]
}
"url" may be any image from the article page or its media library; "crop" cuts text/stamps out of site graphics.
Usage: python -m autopost.split <article-url> <spec.json> [out_dir]   ->  post.jpg, story.jpg, caption.txt
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw

from . import config
from .creatives import (DARK, LIGHT, MARGIN, POST_SIZE, PRIMARY, TALL_SIZE, brand_mark, cover, draw_lines,
                        fit_text, font, gradient, load_image, pill, pill_size)


def _photo(p):
    img = load_image(p["url"])
    if p.get("crop"):
        l, t, r, b = p["crop"]
        img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
    return img


def _labelled(canvas, img, box, name, label, focus=0.35, top=False):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    tile = cover(img, (w, h), focus).convert("RGBA")
    tile.alpha_composite(gradient((w, h), 0, 235, 0.5, top_fade=170))
    canvas.alpha_composite(tile, (x0, y0))
    d = ImageDraw.Draw(canvas)
    lf = font(34)
    lw, lh = pill_size(label, lf, pad=(22, 12))
    nf = font(58)
    while d.textlength(name, font=nf) > w - 56 and nf.size > 30:  # long names shrink to fit the tile
        nf = font(nf.size - 2)
    if top:  # labels under the brand mark, for photos where the face sits low
        ny = y0 + 110
        d.text((x0 + 28, ny), name, font=nf, fill=LIGHT, stroke_width=2, stroke_fill=DARK)
        pill(d, (x0 + 28, ny + nf.size + 16), label, lf, PRIMARY, LIGHT, pad=(22, 12))
    else:
        pill(d, (x0 + 28, y1 - 34 - lh), label, lf, PRIMARY, LIGHT, pad=(22, 12))
        d.text((x0 + 28, y1 - 34 - lh - 20 - nf.size), name, font=nf, fill=LIGHT)


def render_post(spec, path):
    W, H = POST_SIZE
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    ph, gap = 720, 6
    half = (W - gap) // 2
    a, b = spec["people"]
    _labelled(canvas, _photo(a), (0, 0, half, ph), a["name"], a["label"], a.get("focus", 0.35), spec.get("labels_top", False))
    _labelled(canvas, _photo(b), (half + gap, 0, W, ph), b["name"], b["label"], b.get("focus", 0.35), spec.get("labels_top", False))
    brand_mark(canvas, (MARGIN, 50), 32)
    d = ImageDraw.Draw(canvas)
    fh = 100
    y = ph + 30
    _, kh = pill(d, (MARGIN, y), spec["kicker"].upper(), font(30), LIGHT, DARK)
    y += kh + 18
    f, lines, size = fit_text(d, spec["hook"], W - 2 * MARGIN, H - fh - 30 - y, start=74, min_size=44)
    draw_lines(d, (MARGIN, y), lines, f, size, LIGHT)
    d.rectangle([0, H - fh, W, H], fill=PRIMARY)
    fb, fr = font(32), font(30, False)
    d.text((MARGIN, H - fh + 32), spec.get("footer", "Full story · link in bio").upper(), font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - fh + 34), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_story(spec, path):
    W, H = TALL_SIZE
    canvas = Image.new("RGBA", TALL_SIZE, DARK + (255,))
    a, b = spec["people"]
    top, ph, gap = 220, 820, 6
    half = (W - gap) // 2
    _labelled(canvas, _photo(a), (0, top, half, top + ph), a["name"], a["label"], a.get("focus", 0.35), spec.get("labels_top", False))
    _labelled(canvas, _photo(b), (half + gap, top, W, top + ph), b["name"], b["label"], b.get("focus", 0.35), spec.get("labels_top", False))
    brand_mark(canvas, (MARGIN, 130), 40)
    d = ImageDraw.Draw(canvas)
    y = top + ph + 44
    _, kh = pill(d, (MARGIN, y), spec["kicker"].upper(), font(34), LIGHT, DARK)
    y += kh + 20
    f, lines, size = fit_text(d, spec.get("story_hook", spec["hook"]), W - 2 * MARGIN, 190, start=84, min_size=52)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT) + 30
    d.text((MARGIN, y), spec.get("story_cta", "How it happened"), font=font(46), fill=LIGHT)
    d.text((MARGIN, y + 62), "Tap the link below  ↓", font=font(38, False), fill=LIGHT + (215,))
    canvas.convert("RGB").save(path, "JPEG", quality=92)  # bottom ~380px stays clear for the link sticker


def build(url, spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    out = os.path.join(out_dir, f"split-{re.sub(r'[^a-z0-9-]+', '-', slug)}")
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
