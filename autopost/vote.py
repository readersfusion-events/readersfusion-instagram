"""'Vote' creatives: numbered face grid that asks followers to comment / tap through to the reader poll.

Spec (JSON):
{
  "kicker": "FINAL VOTE", "title": "...", "sub": "...",
  "people": [{"image": 4, "name": "Joe Henley", "tag": "Team Riley"}, ...],   # up to 6
  "footer": "COMMENT YOUR NUMBER", "story_cta": "Vote in our poll",
  "caption": "...", "hashtags": ["..."]
}
Usage: python -m autopost.vote <article-url> <spec.json> [out_dir]
Writes post.jpg (4:5), story.jpg (9:16, bottom left clear for the link sticker) and caption.txt.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

from . import config
from .creatives import (DARK, LIGHT, MARGIN, POST_SIZE, PRIMARY, TALL_SIZE, article_image, brand_mark, cover,
                        draw_lines, fit_text, font, gradient, pill)
from .feed import fetch_by_url


def _img(a, p):
    """The person's photo, cropped by an optional [l, t, r, b] fraction box (to cut baked-in text)."""
    im = article_image(a, p["image"])
    if p.get("crop"):
        l, t, r, b = p["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    return im


def _backdrop(a, people, size):
    W, H = size
    bg = Image.new("RGB", size, DARK)
    sw = W // len(people)
    for k, p in enumerate(people):
        bg.paste(cover(_img(a, p), (sw + 2, H), 0.25), (k * sw, 0))
    bg = bg.filter(ImageFilter.GaussianBlur(28)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", size, DARK + (175,)))
    # warm brand glow at the top
    glow = Image.new("RGBA", size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r in range(0, 520, 8):
        gd.ellipse([W // 2 - 900 + r, -700 + r, W // 2 + 900 - r, 500 - r], fill=PRIMARY + (3,))
    bg.alpha_composite(glow)
    return bg


def _grid(canvas, a, people, box, one_row=False):
    """3 on top, the rest below; big number badge, name and tag on each tile."""
    d = ImageDraw.Draw(canvas)
    x0, y0, x1, y1 = box
    gap = 16
    rows = [people[:3], people[3:]] if len(people) > 3 and not one_row else [people]
    if one_row:
        gap = 12
    cell_h = (y1 - y0 - gap * (len(rows) - 1)) // len(rows)
    k, y = 0, y0
    for row in rows:
        cw = (x1 - x0 - gap * (len(row) - 1)) // len(row)
        x = x0 + ((x1 - x0) - (cw * len(row) + gap * (len(row) - 1))) // 2
        for p in row:
            k += 1
            tile = cover(_img(a, p), (cw, cell_h), p.get("focus", 0.22)).convert("RGBA")
            tile.alpha_composite(gradient((cw, cell_h), 0, 235, 0.5))
            mask = Image.new("L", (cw, cell_h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, cell_h - 1], 26, fill=255)
            canvas.paste(tile, (x, y), mask)
            d.rounded_rectangle([x, y, x + cw - 1, y + cell_h - 1], 26, outline=LIGHT + (90,), width=2)
            # number badge (not on keyword tiles: the keyword is the call to action)
            bs = 0 if (p.get("keyword") or p.get("no_number")) else 86
            if bs:
                d.ellipse([x + 16, y + 16, x + 16 + bs, y + 16 + bs], fill=PRIMARY, outline=LIGHT, width=4)
                t = str(k)
                nf = font(54)
                d.text((x + 16 + bs / 2 - d.textlength(t, font=nf) / 2, y + 16 + 10), t, font=nf, fill=LIGHT)
            # name + tag
            nf2, tf = (font(26), font(21, False)) if one_row else (font(34), font(26, False))
            name = p["name"]
            while d.textlength(name, font=nf2) > cw - 32 and nf2.size > 24:
                nf2 = font(nf2.size - 2)
            if p.get("keyword"):
                # name small, the vote keyword big in a white pill
                kf = font(40)
                kw = p["keyword"]
                while d.textlength(kw, font=kf) > cw - 72 and kf.size > 24:
                    kf = font(kf.size - 2)
                nf3 = font(26, False)
                d.text((x + 18, y + cell_h - 118), name, font=nf3, fill=LIGHT)
                pill(d, (x + 16, y + cell_h - 78), kw, kf, LIGHT, PRIMARY, pad=(20, 8))
            elif one_row:
                first, _, last = name.partition(" ")
                d.text((x + 12, y + cell_h - 104), first, font=nf2, fill=LIGHT)
                d.text((x + 12, y + cell_h - 74), last, font=nf2, fill=LIGHT)
                d.text((x + 12, y + cell_h - 38), p.get("tag", ""), font=tf, fill=(255, 175, 185))
            else:
                d.text((x + 18, y + cell_h - 92), name, font=nf2, fill=LIGHT)
                d.text((x + 18, y + cell_h - 48), p.get("tag", ""), font=tf, fill=(255, 175, 185))
            x += cw + gap
        y += cell_h + gap


def _header(canvas, spec, W, top, title_h):
    d = ImageDraw.Draw(canvas)
    _, ph = pill(d, (MARGIN, top), spec["kicker"].upper(), font(36), PRIMARY, LIGHT, pad=(28, 14))
    y = top + ph + 26
    f, lines, size = fit_text(d, spec["title"], W - 2 * MARGIN, title_h, start=104, min_size=60)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT, shadow=True) + 16
    if spec.get("sub"):
        sf, sl, ss = fit_text(d, spec["sub"], W - 2 * MARGIN, 110, start=38, min_size=28, bold=False)
        y = draw_lines(d, (MARGIN, y), sl, sf, ss, LIGHT + (225,), spacing=1.25)
    return int(y)


def render_post(a, spec, path):
    W, H = POST_SIZE
    canvas = _backdrop(a, spec["people"], POST_SIZE)
    brand_mark(canvas, (MARGIN, 54), 34)
    y = _header(canvas, spec, W, 130, 240)
    d = ImageDraw.Draw(canvas)
    fh = 100
    d.rectangle([0, H - fh, W, H], fill=PRIMARY)
    fb, fr = font(34), font(30, False)
    d.text((MARGIN, H - fh + 30), spec.get("footer", "COMMENT YOUR NUMBER").upper() + "  ↓", font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - fh + 33), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    _grid(canvas, a, spec["people"], (MARGIN, y + 34, W - MARGIN, H - fh - 36))
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_story(a, spec, path):
    W, H = TALL_SIZE
    canvas = _backdrop(a, spec["people"], TALL_SIZE)
    brand_mark(canvas, (MARGIN, 110), 40)
    y = _header(canvas, dict(spec, sub=spec.get("story_sub", spec.get("sub", ""))), W, 210, 300)
    sticker_zone = 380  # bottom area left clear for the link sticker
    cta_y = H - sticker_zone - 110
    d = ImageDraw.Draw(canvas)
    grid_bottom = cta_y - 40
    if spec.get("big_line"):
        # red band with the one number/fact people must remember
        bh = 150
        by = cta_y - 30 - bh
        d.rounded_rectangle([MARGIN, by, W - MARGIN, by + bh], 28, fill=PRIMARY)
        lf = font(34, False)
        d.text((MARGIN + 36, by + bh / 2 - 22), spec.get("big_label", ""), font=lf, fill=LIGHT)
        bf = font(96)
        bw = d.textlength(spec["big_line"], font=bf)
        d.text((W - MARGIN - 36 - bw, by + bh / 2 - 60), spec["big_line"], font=bf, fill=LIGHT)
        grid_bottom = by - 26
    if spec.get("teasers"):
        # checklist card: what the page answers, without giving the answers away
        tf = font(38, False)
        rows = spec["teasers"]
        rh = 74
        th_ = spec.get("teaser_title", "")
        hh = 64 if th_ else 0
        bh = 40 + hh + rh * len(rows) + 24
        by = cta_y - 30 - bh
        d.rounded_rectangle([MARGIN, by, W - MARGIN, by + bh], 28, fill=(255, 255, 255, 235))
        yy = by + 34
        if th_:
            d.text((MARGIN + 40, yy), th_.upper(), font=font(32), fill=PRIMARY)
            yy += hh
        for r in rows:
            cx, cy = MARGIN + 58, yy + 24
            d.ellipse([cx - 22, cy - 22, cx + 22, cy + 22], fill=PRIMARY)
            d.line([(cx - 10, cy + 1), (cx - 3, cy + 9), (cx + 11, cy - 8)], fill=LIGHT, width=6)
            d.text((MARGIN + 100, yy), r, font=tf, fill=DARK)
            yy += rh
        grid_bottom = by - 26
    _grid(canvas, a, spec["people"], (MARGIN, y + 30, W - MARGIN, grid_bottom), one_row=spec.get("one_row", False))
    d.text((MARGIN, cta_y), spec.get("story_cta", "Vote in our poll"), font=font(52), fill=LIGHT)
    d.text((MARGIN, cta_y + 66), "Tap the link below  ↓", font=font(38, False), fill=LIGHT + (215,))
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def build(url, spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    a = fetch_by_url(url, config.SITE_URL)
    if a is None:
        sys.exit("Article not found on the website.")
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    out = os.path.join(out_dir, f"vote-{re.sub(r'[^a-z0-9-]+', '-', slug)}")
    os.makedirs(out, exist_ok=True)
    if not spec.get("story_only"):
        render_post(a, spec, os.path.join(out, "post.jpg"))
    render_story(a, spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
