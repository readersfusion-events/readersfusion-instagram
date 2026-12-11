"""Shareable tribute cards for eliminated contestants (made to be reshared by them and their fans).

Spec (JSON):
{
  "show": "ROADIES REBIRTH",
  "cover": {"title": "Thank you, Tushar & Sneha", "sub": "..."},
  "people": [{"image": 1, "name": "Tushar", "tag": "NewG", "quote": "...", "text": "...", "stat": "..."}],
  "signoff": "The journey ends. The respect stays.",
  "caption": "...", "hashtags": ["..."]
}
Usage: python -m autopost.tribute <article-url> <spec.json> [out_dir]
Writes a carousel (01_cover.jpg, 02_<name>.jpg …), one 9:16 story per person and caption.txt.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

from . import config
from .creatives import DARK, LIGHT, MARGIN, POST_SIZE, TALL_SIZE, article_image, cover, draw_lines, fit_text, font
from .feed import fetch_by_url

GOLD = (222, 184, 104)


def _bg(img, size):
    bg = cover(img, size, 0.3).filter(ImageFilter.GaussianBlur(45)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", size, DARK + (205,)))
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    W, H = size
    for r in range(0, 600, 10):
        gd.ellipse([W // 2 - 700 + r, int(H * 0.32) - 700 + r, W // 2 + 700 - r, int(H * 0.32) + 700 - r],
                   fill=GOLD + (2,))
    bg.alpha_composite(glow)
    return bg


def _framed(img, box_w, box_h, radius=36):
    """Portrait in a rounded frame with a thin gold border."""
    p = cover(img, (box_w, box_h), 0.25).convert("RGBA")
    mask = Image.new("L", (box_w, box_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, box_w - 1, box_h - 1], radius, fill=255)
    out = Image.new("RGBA", (box_w + 16, box_h + 16), (0, 0, 0, 0))
    ImageDraw.Draw(out).rounded_rectangle([0, 0, box_w + 15, box_h + 15], radius + 8, fill=GOLD + (255,))
    out.paste(p, (8, 8), mask)
    return out


def _center(d, y, text, fnt, fill, W):
    d.text(((W - d.textlength(text, font=fnt)) / 2, y), text, font=fnt, fill=fill)


def _kicker(d, y, text, W):
    f = font(30)
    tw = d.textlength(text, font=f)
    _center(d, y, text, f, GOLD, W)
    d.line([(W / 2 - tw / 2 - 90, y + 19), (W / 2 - tw / 2 - 24, y + 19)], fill=GOLD, width=3)
    d.line([(W / 2 + tw / 2 + 24, y + 19), (W / 2 + tw / 2 + 90, y + 19)], fill=GOLD, width=3)


def _centered_block(d, text, fnt_size, max_w, max_h, y, W, bold, fill, min_size=28, spacing=1.2):
    f, lines, size = fit_text(d, text, max_w, max_h, start=fnt_size, min_size=min_size, bold=bold, spacing=spacing)
    for ln in lines:
        _center(d, y, ln, f, fill, W)
        y += int(size * spacing)
    return y


def render_person(a, show, p, signoff, size, path, story=False):
    W, H = size
    img = article_image(a, p["image"])
    canvas = _bg(img, size)
    d = ImageDraw.Draw(canvas)
    top = 150 if story else 70
    _kicker(d, top, f"{show}  ·  {p.get('tag', '').upper()}", W)

    fw, fh = (600, 750) if story else (540, 675)
    frame = _framed(img, fw, fh)
    fy = top + 70
    canvas.alpha_composite(frame, ((W - frame.width) // 2, fy))
    y = fy + frame.height + (40 if story else 26)

    _center(d, y, p["name"].upper(), font(96 if story else 84), LIGHT, W)
    y += (118 if story else 100)
    y = _centered_block(d, p["quote"], 52 if story else 46, W - 2 * MARGIN, 130, y, W, True, GOLD)
    y += 14
    y = _centered_block(d, p["text"], 36 if story else 32, W - 2 * MARGIN - 40, 140 if story else 100, y, W,
                        False, LIGHT + (230,), min_size=26, spacing=1.3)
    if p.get("stat"):
        y += 18
        _center(d, y, p["stat"], font(30 if story else 28), GOLD + (230,), W)
    # sign-off and quiet branding
    sy = max(y + 70, H - 560) if story else H - 92  # story: bottom ~500px left clear for tags / link sticker
    _center(d, sy, signoff, font(34 if story else 30, False), LIGHT + (200,), W)
    _center(d, sy + (52 if story else 44), config.SITE_DISPLAY, font(26), LIGHT + (150,), W)
    canvas.convert("RGB").save(path, "JPEG", quality=93)


def render_cover(a, spec, path):
    W, H = POST_SIZE
    people = spec["people"]
    canvas = _bg(article_image(a, people[0]["image"]), POST_SIZE)
    d = ImageDraw.Draw(canvas)
    _kicker(d, 80, spec["show"], W)
    n = len(people)
    fw = (W - 2 * MARGIN - (n - 1) * 30) // n - 16
    fh = int(fw * 1.25)
    x = (W - (n * (fw + 16) + (n - 1) * 30)) // 2
    for p in people:
        canvas.alpha_composite(_framed(article_image(a, p["image"]), fw, fh), (x, 160))
        _center_x = x + (fw + 16) / 2
        f = font(40)
        nm = p["name"].upper()
        d.text((_center_x - d.textlength(nm, font=f) / 2, 160 + fh + 30), nm, font=f, fill=LIGHT)
        x += fw + 16 + 30
    y = 160 + fh + 110
    y = _centered_block(d, spec["cover"]["title"], 78, W - 2 * MARGIN, 95, y, W, True, LIGHT, min_size=50, spacing=1.12)
    y += 10
    _centered_block(d, spec["cover"].get("sub", ""), 34, W - 2 * MARGIN, 100, y, W, False, GOLD, min_size=26,
                    spacing=1.3)
    _center(d, H - 92, spec["signoff"], font(30, False), LIGHT + (200,), W)
    _center(d, H - 48, config.SITE_DISPLAY, font(26), LIGHT + (150,), W)
    canvas.convert("RGB").save(path, "JPEG", quality=93)


def build(url, spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    a = fetch_by_url(url, config.SITE_URL)
    if a is None:
        sys.exit("Article not found on the website.")
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    out = os.path.join(out_dir, f"tribute-{re.sub(r'[^a-z0-9-]+', '-', slug)}")
    os.makedirs(out, exist_ok=True)
    render_cover(a, spec, os.path.join(out, "01_cover.jpg"))
    for k, p in enumerate(spec["people"], start=2):
        nm = re.sub(r"[^a-z0-9]+", "-", p["name"].lower()).strip("-")
        render_person(a, spec["show"], p, spec["signoff"], POST_SIZE, os.path.join(out, f"{k:02d}_{nm}.jpg"))
        render_person(a, spec["show"], p, spec["signoff"], TALL_SIZE, os.path.join(out, f"story_{nm}.jpg"), story=True)
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
