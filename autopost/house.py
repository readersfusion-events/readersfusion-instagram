"""The @readersfusiondaily house post (the look of the page grid): photo or photo strip fading into charcoal,
'| READERS FUSION' mark top-left, red kicker pill, big white headline, one white line, red footer bar with
'… · LINK IN BIO' on the left and readersfusion.com on the right.

Spec (JSON):
{
  "slug": "...",
  "photos": [{"url": "...", "crop": [l,t,r,b], "focus": 0.25}, ...],   # 1 = full-width photo, 2+ = strip
  "kicker": "THE GILDED AGE · HBO",
  "headline": "34 finale photos. Zero Marian."  (or a list of lines for explicit breaks),
  "line": "Will Larry find out? The finale is Sunday.",
  "footer": "WILL LARRY FIND OUT? · LINK IN BIO",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.house <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import os
import sys

from PIL import Image, ImageDraw

from . import config
from .creatives import (DARK, LIGHT, MARGIN, POST_SIZE, PRIMARY, brand_mark, cover, draw_lines, fit_text, font,
                        gradient, load_image, pill)


def _photo(p):
    im = load_image(p["url"]).convert("RGB")
    if p.get("crop"):
        l, t, r, b = p["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    return im


def render_post(spec, path):
    W, H = POST_SIZE
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    photo_h = int(H * spec.get("photo_frac", 0.60))
    photos = spec["photos"]
    if len(photos) == 1:
        canvas.paste(cover(_photo(photos[0]), (W, photo_h), photos[0].get("focus", 0.3)), (0, 0))
    else:
        gap = 6
        cw = (W - gap * (len(photos) - 1)) // len(photos)
        for i, p in enumerate(photos):
            canvas.paste(cover(_photo(p), (cw, photo_h), p.get("focus", 0.25)), (i * (cw + gap), 0))
    canvas.alpha_composite(gradient((W, photo_h), 0, 200, 0.6, top_fade=110), (0, 0))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)

    footer_h = 110
    y = photo_h - 34
    _, ph = pill(d, (MARGIN, y), spec["kicker"].upper(), font(32), PRIMARY, LIGHT)
    y += ph + 26
    line = spec.get("line", "")
    room = H - footer_h - y - 36
    if isinstance(spec["headline"], list):  # explicit line breaks
        lines = spec["headline"]
        size = 92
        f = font(size)
        while (max(d.textlength(ln, font=f) for ln in lines) > W - 2 * MARGIN
               or len(lines) * size * 1.14 > room * (0.66 if line else 1)) and size > 44:
            size -= 2
            f = font(size)
    else:
        f, lines, size = fit_text(d, spec["headline"], W - 2 * MARGIN, room * (0.66 if line else 1), start=84, min_size=44)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT) + 14
    if line:
        lf, llines, lsize = fit_text(d, line, W - 2 * MARGIN, H - footer_h - y - 30, start=38, min_size=26, bold=False)
        draw_lines(d, (MARGIN, y), llines, lf, lsize, LIGHT + (225,), spacing=1.3)

    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(34), font(34, False)
    ftxt = spec["footer"].upper()
    room_f = W - 2 * MARGIN - d.textlength(config.SITE_DISPLAY, font=fr) - 36
    while d.textlength(ftxt, font=fb) > room_f and fb.size > 22:
        fb = font(fb.size - 1)
    d.text((MARGIN, H - footer_h + 37 + (34 - fb.size) // 2), ftxt, font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 37), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_landscape(spec, path, size=(1200, 630)):
    """Same house look, landscape (Facebook / X link-post size): text panel left, photo strip right."""
    W, H = size
    canvas = Image.new("RGBA", size, DARK + (255,))
    photos = spec["photos"]
    footer_h = 70
    px0 = int(W * 0.46)
    ph = H - footer_h
    gap = 5
    cw = (W - px0 - gap * (len(photos) - 1)) // len(photos)
    for i, p in enumerate(photos):
        canvas.paste(cover(_photo(p), (cw, ph), p.get("focus", 0.25)), (px0 + i * (cw + gap), 0))
    # fade the strip into the text panel
    fade = Image.linear_gradient("L").rotate(90).resize((36, ph))
    if not spec.get("no_fade"):
        canvas.paste(Image.new("RGBA", (36, ph), DARK + (255,)), (px0, 0), fade.point(lambda v: int(v * 0.8)))
    brand_mark(canvas, (40, 34), 26)
    d = ImageDraw.Draw(canvas)
    x, y = 40, 96
    _, ph_ = pill(d, (x, y), spec["kicker"].upper(), font(22), PRIMARY, LIGHT, pad=(18, 9))
    y += ph_ + 18
    lines = spec["headline"] if isinstance(spec["headline"], list) else [spec["headline"]]
    size_ = 66
    f = font(size_)
    while max(d.textlength(ln, font=f) for ln in lines) > px0 - 60 and size_ > 32:
        size_ -= 2
        f = font(size_)
    y = draw_lines(d, (x, y), lines, f, size_, LIGHT) + 12
    if spec.get("line"):
        lf, ll, ls = fit_text(d, spec["line"], px0 - 70, ph - y - 20, start=26, min_size=18, bold=False)
        draw_lines(d, (x, y), ll, lf, ls, LIGHT + (225,), spacing=1.3)
    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(24), font(24, False)
    ftxt = spec.get("footer_landscape", spec["footer"]).upper()
    d.text((40, H - footer_h + 22), ftxt, font=fb, fill=LIGHT)
    d.text((W - 40 - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 22), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "house-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    if spec.get("landscape"):  # also a 1200x630 version for Facebook / X
        render_landscape(spec, os.path.join(out, "landscape.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
