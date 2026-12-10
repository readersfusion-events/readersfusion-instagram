"""Instagram carousel (up to 10 slides, 4:5) from a hand-written JSON spec.

Spec:
{
  "cover": {"kicker": "...", "hook": "...", "sub": "...", "image": 0},
  "cards": [{"num": "1", "name": "...", "chips": ["16", "Delano, CA", "Team Kelly"],
             "text": "...", "extra_label": "SONG TO WATCH", "extra": "...", "image": 2}],
  "end":   {"kicker": "...", "title": "...", "sub": "...", "images": [2, 1, 3, 4, 5]},
  "caption": "...", "hashtags": ["..."]
}
Usage: python -m autopost.carousel <article-url> <spec.json> [out_dir]
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw

from . import config
from .creatives import (DARK, LIGHT, MARGIN, POST_SIZE, PRIMARY, article_image, brand_mark, cover, draw_lines,
                        fit_text, font, gradient, pill, pill_size, wrap)
from .feed import fetch_by_url

W, H = POST_SIZE


def _page(d, i, n):
    t = f"{i}/{n}"
    f = font(28)
    w = d.textlength(t, font=f)
    d.rounded_rectangle([W - MARGIN - w - 28, 50, W - MARGIN, 96], 23, fill=(0, 0, 0, 140))
    d.text((W - MARGIN - w - 14, 56), t, font=f, fill=LIGHT)


def _footer(d, left):
    fh = 96
    d.rectangle([0, H - fh, W, H], fill=PRIMARY)
    fb, fr = font(30), font(30, False)
    d.text((MARGIN, H - fh + 31), left, font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - fh + 31), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    return fh


def render_cover(a, c, i, n, path):
    if c.get("collage"):  # vertical strips of several photos (avoids site graphics with baked-in text)
        canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
        ids = c["collage"]
        sw, gap = W // len(ids), 6
        for k, idx in enumerate(ids):
            strip = cover(article_image(a, idx), (sw - gap, int(H * 0.72)), 0.2)
            canvas.paste(strip, (k * sw + gap // 2, 0))
        canvas.alpha_composite(gradient(POST_SIZE, 30, 255, 0.38, top_fade=150))
    else:
        canvas = cover(article_image(a, c.get("image", 0)), POST_SIZE, 0.3).convert("RGBA")
        canvas.alpha_composite(gradient(POST_SIZE, 40, 245, 0.30, top_fade=150))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)
    _page(d, i, n)
    fh = _footer(d, "SWIPE  →")
    sub = c.get("sub", "")
    sf, sl, ss = fit_text(d, sub, W - 2 * MARGIN, 110, start=38, min_size=28, bold=False) if sub else (None, [], 0)
    sub_h = int(len(sl) * ss * 1.25)
    f, lines, size = fit_text(d, c["hook"], W - 2 * MARGIN, 380, start=96, min_size=54)
    y = H - fh - 60 - sub_h - (24 if sub else 0) - int(len(lines) * size * 1.14)
    _, ph = pill(d, (MARGIN, y - 80), c["kicker"].upper(), font(32), PRIMARY, LIGHT)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT, shadow=True) + 24
    if sub:
        draw_lines(d, (MARGIN, y), sl, sf, ss, LIGHT + (230,), spacing=1.25)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_card(a, c, i, n, path):
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    photo_h = int(H * 0.58)
    if c.get("image") is None:  # no photo for this item: branded panel
        panel = Image.new("RGBA", (W, photo_h), DARK + (255,))
        pd = ImageDraw.Draw(panel)
        for yy in range(photo_h):
            t = yy / photo_h
            col = tuple(int(PRIMARY[k] * (1 - t) * 0.85 + DARK[k] * (0.15 + t * 0.85)) for k in range(3))
            pd.line([(0, yy), (W, yy)], fill=col + (255,))
        canvas.alpha_composite(panel, (0, 0))
    else:
        canvas.paste(cover(article_image(a, c["image"]), (W, photo_h), 0.25), (0, 0))
        canvas.alpha_composite(gradient((W, photo_h), 0, 255, 0.55, top_fade=120), (0, 0))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)
    _page(d, i, n)
    fh = _footer(d, c.get("footer", "FULL STORY · LINK IN BIO").upper())

    # big number + name sitting on the bottom of the photo
    y = photo_h - 150
    nf = font(120)
    num = c.get("num", "")
    x = MARGIN
    if num:
        d.text((x, y - 40), num, font=nf, fill=PRIMARY)
        x += int(d.textlength(num, font=nf)) + 26
    f, lines, size = fit_text(d, c["name"], W - x - MARGIN, 140, start=84, min_size=50)
    draw_lines(d, (x, y + 40 - (len(lines) - 1) * size), lines, f, size, LIGHT, shadow=True)

    # chips: age · hometown · coach
    y = photo_h + 22
    cx = MARGIN
    for chip in c.get("chips", []):
        w, h = pill_size(chip, font(30))
        if cx + w > W - MARGIN:
            cx, y = MARGIN, y + h + 12
        pill(d, (cx, y), chip, font(30), LIGHT, DARK)
        cx += w + 12
    y += 80

    bottom = H - fh - 34
    extra = c.get("extra", "")
    ex_h = 0
    if extra:
        ef = font(34, False)
        el = wrap(d, extra, ef, W - 2 * MARGIN - 22)
        ex_h = 30 + 10 + len(el) * 42
    tf, tl, ts = fit_text(d, c["text"], W - 2 * MARGIN, bottom - y - ex_h - 26, start=46, min_size=30)
    y = draw_lines(d, (MARGIN, y), tl, tf, ts, LIGHT, spacing=1.2) + 26
    if extra:
        y = max(y, bottom - ex_h)
        d.rectangle([MARGIN, y + 2, MARGIN + 6, y + ex_h - 8], fill=PRIMARY)
        d.text((MARGIN + 22, y), c.get("extra_label", "").upper(), font=font(26), fill=(255, 160, 170))
        draw_lines(d, (MARGIN + 22, y + 40), el, ef, 34, LIGHT + (230,), spacing=1.22)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_end(a, c, i, n, path):
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)
    _page(d, i, n)
    fh = _footer(d, c.get("footer", "COMMENT BELOW  ↓"))
    y = 150
    _, ph = pill(d, (MARGIN, y), c["kicker"].upper(), font(32), PRIMARY, LIGHT)
    y += ph + 24
    f, lines, size = fit_text(d, c["title"], W - 2 * MARGIN, 230, start=96, min_size=56)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT) + 18
    if c.get("sub"):
        sf, sl, ss = fit_text(d, c["sub"], W - 2 * MARGIN, 100, start=38, min_size=28, bold=False)
        y = draw_lines(d, (MARGIN, y), sl, sf, ss, LIGHT + (220,), spacing=1.25)
    y = int(y + 40)

    # numbered face grid: 3 on top, rest below
    imgs = c.get("images", [])
    gap = 18
    rows = [imgs[:3], imgs[3:]] if len(imgs) > 3 else [imgs]
    avail = H - fh - 40 - y
    cell_h = int((avail - gap * (len(rows) - 1)) // len(rows))
    k = 0
    for row in rows:
        cw = int((W - 2 * MARGIN - gap * (len(row) - 1)) // max(1, len(row)))
        x = MARGIN
        for idx in row:
            k += 1
            tile = cover(article_image(a, idx), (cw, cell_h), 0.25).convert("RGBA")
            tile.alpha_composite(gradient((cw, cell_h), 0, 200, 0.6))
            mask = Image.new("L", (cw, cell_h), 0)
            ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw, cell_h], 22, fill=255)
            canvas.paste(tile, (int(x), int(y)), mask)
            if c.get("numbered", True):
                d.ellipse([x + 14, y + 14, x + 78, y + 78], fill=PRIMARY)
                t = str(k)
                d.text((x + 46 - d.textlength(t, font=font(40)) / 2, y + 20), t, font=font(40), fill=LIGHT)
            label = (c.get("names") or [""] * 10)[k - 1]
            if label:
                lf = font(30)
                d.text((x + 16, y + cell_h - 48), label, font=lf, fill=LIGHT)
            x += cw + gap
        y += cell_h + gap
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def build(url: str, spec_path: str, out_dir: str = "ready"):
    spec = json.load(open(spec_path))
    # Always load from the website (same photo order the plan was written against)
    a = fetch_by_url(url, config.SITE_URL)
    if a is None:
        sys.exit("Article not found on the website.")
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    out = os.path.join(out_dir, f"carousel-{slug}")
    os.makedirs(out, exist_ok=True)
    n = 1 + len(spec["cards"]) + (1 if spec.get("end") else 0)
    paths = []
    p = os.path.join(out, "01_cover.jpg"); render_cover(a, spec["cover"], 1, n, p); paths.append(p)
    for j, card in enumerate(spec["cards"], start=2):
        p = os.path.join(out, f"{j:02d}_{re.sub(r'[^a-z0-9]+', '-', card['name'].lower()).strip('-')[:30]}.jpg"); render_card(a, card, j, n, p); paths.append(p)
    if spec.get("end"):
        p = os.path.join(out, f"{n:02d}_vote.jpg"); render_end(a, spec["end"], n, n, p); paths.append(p)
    if spec.get("story"):
        from .copywriter import Plan
        from .creatives import render_story
        st = spec["story"]
        plan = Plan(format="post", format_reason="carousel story", kicker=st["kicker"], hook=st["hook"],
                    hook_image=st.get("image", 0), image_crop=st.get("image_crop"), slides=[],
                    story_teaser=st.get("teaser", ""), caption="", hashtags=[], alt_text="")
        p = os.path.join(out, "story.jpg"); render_story(a, plan, p); paths.append(p)
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print("\n".join(paths))
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
