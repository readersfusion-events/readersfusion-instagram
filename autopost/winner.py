"""Winner celebration post + story, in the site's 'WINS!' style: purple-to-gold rays, confetti, gold-framed
photo, big cream name with a yellow 'WINS!', red pill and the ReadersFusion badge.

Spec (JSON):
{
  "slug": "the-voice-season-30-winner",
  "pill": "THE VOICE SEASON 30",
  "name": "JOE HENLEY", "shout": "WINS!",
  "sub": "TEAM RILEY TAKES THE TITLE",
  "line": "Riley Green's first win as a coach",
  "image": {"url": "...", "crop": [l, t, r, b]},
  "footer": "Full results · link in bio",
  "story_cta": "Who came 2nd?", "story_cta_sub": "Tap the link below",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.winner <spec.json> [out_dir]  ->  post.jpg, story.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import POST_SIZE, TALL_SIZE, font, load_image, cover
from .mystery import rf_badge

CREAM = (255, 246, 226)
YELLOW = (255, 204, 48)
SHADOW = (58, 10, 40)
RED = (214, 32, 52)
GOLD = (236, 184, 52)
CONFETTI = [(255, 204, 48), (232, 64, 96), (80, 200, 230), (255, 255, 255), (150, 90, 230), (255, 140, 60)]


BG_STOPS = ((112, 18, 58), (92, 30, 120), (182, 122, 26))


def _bg(size, seed=4, stops=None):
    W, H = size
    c0, c1, c2 = stops or BG_STOPS
    base = Image.new("RGB", size)
    px = base.load()
    for y in range(H):
        for x in range(0, W):
            t = min(1.0, max(0.0, (x / W) * 0.75 + (y / H) * 0.25))
            if t < 0.5:
                k = t / 0.5
                c = [int(a + (b - a) * k) for a, b in zip(c0, c1)]
            else:
                k = (t - 0.5) / 0.5
                c = [int(a + (b - a) * k) for a, b in zip(c1, c2)]
            px[x, y] = tuple(c)
    canvas = base.convert("RGBA")
    # sun rays from the photo's side
    rays = Image.new("L", size, 0)
    rd = ImageDraw.Draw(rays)
    ox, oy, R = W * 0.62, H * 0.38, max(W, H) * 1.5
    n = 28
    for i in range(n):
        if i % 2:
            continue
        a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        rd.polygon([(ox, oy), (ox + R * math.cos(a0), oy + R * math.sin(a0)),
                    (ox + R * math.cos(a1), oy + R * math.sin(a1))], fill=34)
    canvas.paste(Image.new("RGBA", size, (255, 236, 190, 255)), (0, 0), rays.filter(ImageFilter.GaussianBlur(3)))
    # confetti
    rnd = random.Random(seed)
    conf = Image.new("RGBA", size, (0, 0, 0, 0))
    for _ in range(int(W * H / 9000)):
        w, h = rnd.randint(8, 22), rnd.randint(4, 9)
        piece = Image.new("RGBA", (w, h), rnd.choice(CONFETTI) + (255,))
        piece = piece.rotate(rnd.uniform(0, 180), expand=True, resample=Image.BICUBIC)
        conf.alpha_composite(piece, (rnd.randrange(0, W - 30), rnd.randrange(0, H - 30)))
    canvas.alpha_composite(conf)
    return canvas


def _photo(canvas, img, box, crop=None, focus=0.25):
    if crop:
        l, t, r, b = crop
        img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    # soft shadow, gold frame, photo
    sh = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 10, y0 + 18, x1 + 22, y1 + 26], 34, fill=170)
    canvas.paste(Image.new("RGBA", canvas.size, (30, 6, 24, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x0 - 14, y0 - 14, x1 + 14, y1 + 14], 34, fill=GOLD)
    d.rounded_rectangle([x0 - 4, y0 - 4, x1 + 4, y1 + 4], 26, fill=(40, 16, 40))
    ph = cover(img, (w, h), focus).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], 22, fill=255)
    canvas.paste(ph, (x0, y0), m)


def _shout(canvas, cx, y, text, size, fill, max_w):
    """Big centred caps with a dark outline and drop shadow, like the site's headline."""
    d = ImageDraw.Draw(canvas)
    f = font(size)
    while d.textlength(text, font=f) > max_w and size > 40:
        size -= 4
        f = font(size)
    w = d.textlength(text, font=f)
    x = cx - w / 2
    sw = max(4, size // 22)
    d.text((x + size * 0.05, y + size * 0.06), text, font=f, fill=SHADOW, stroke_width=sw, stroke_fill=SHADOW)
    d.text((x, y), text, font=f, fill=fill, stroke_width=sw, stroke_fill=SHADOW)
    bb = f.getbbox(text)
    return y + bb[3]


def _pill(d, cx, y, text, size, bg=RED, fg=(255, 255, 255)):
    f = font(size)
    w = d.textlength(text, font=f) + size * 1.6
    h = int(size * 2.0)
    d.rounded_rectangle([cx - w / 2, y, cx + w / 2, y + h], radius=h // 2, fill=bg)
    bb = f.getbbox(text)
    d.text((cx - w / 2 + size * 0.8, y + (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=fg)
    return y + h


def _badge_centered(canvas, cx, y, h):
    bw = rf_badge(Image.new("RGBA", (canvas.width, 300)), 0, 0, h)
    rf_badge(canvas, int(cx - bw / 2), int(y), h)
    return bw


def _stops(spec):
    p = spec.get("palette", {}).get("bg")
    return tuple(tuple(c) for c in p) if p else None


def _shout_color(spec):
    return tuple(spec.get("palette", {}).get("shout", YELLOW))


def render_post(spec, img, path):
    W, H = POST_SIZE
    cx = W // 2
    canvas = _bg(POST_SIZE, stops=_stops(spec))
    d = ImageDraw.Draw(canvas)
    _pill(d, cx, 46, spec["pill"].upper(), 30)
    _photo(canvas, img, (cx - 250, 150, cx + 250, 725), spec["image"].get("crop"), spec["image"].get("focus", 0.2))
    y = _shout(canvas, cx, 752, spec["name"], 112, CREAM, W - 100) + 8
    y = _shout(canvas, cx, y, spec["shout"], 150, _shout_color(spec), W - 100) + 18
    d = ImageDraw.Draw(canvas)
    sf = font(32)
    d.text((cx - d.textlength(spec["sub"], font=sf) / 2, y), spec["sub"], font=sf, fill=(255, 255, 255))
    y += 56
    if spec.get("line"):
        lf = font(30, False)
        d.text((cx - d.textlength(spec["line"], font=lf) / 2, y), spec["line"], font=lf, fill=CREAM)
    # bottom row: RF badge + white pill
    by = H - 112
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, 84)
    ff = font(28)
    pw = d.textlength(spec["footer"].upper(), font=ff) + 50
    total = bw + 24 + pw
    x = cx - total / 2
    rf_badge(canvas, int(x), by, 84)
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x + bw + 24, by + 14, x + bw + 24 + pw, by + 70], radius=28, fill=(255, 255, 255))
    d.text((x + bw + 24 + 25, by + 27), spec["footer"].upper(), font=ff, fill=(140, 16, 28))
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def render_story(spec, img, path):
    W, H = TALL_SIZE
    cx = W // 2
    canvas = _bg(TALL_SIZE, seed=9, stops=_stops(spec))
    _badge_centered(canvas, cx, 110, 84)
    d = ImageDraw.Draw(canvas)
    _pill(d, cx, 226, spec["pill"].upper(), 32)
    _photo(canvas, img, (cx - 270, 340, cx + 270, 990), spec["image"].get("crop"), spec["image"].get("focus", 0.2))
    y = _shout(canvas, cx, 1020, spec["name"], 120, CREAM, W - 100) + 8
    y = _shout(canvas, cx, y, spec["shout"], 168, _shout_color(spec), W - 100) + 20
    d = ImageDraw.Draw(canvas)
    sf = font(34)
    d.text((cx - d.textlength(spec["sub"], font=sf) / 2, y), spec["sub"], font=sf, fill=(255, 255, 255))
    y += 76
    y = _pill(d, cx, y, spec["story_cta"], 34, bg=(255, 255, 255), fg=(140, 16, 28)) + 16
    sub = spec.get("story_cta_sub", "Tap the link below") + "  ↓"
    lf = font(32, False)
    d.text((cx - d.textlength(sub, font=lf) / 2, y), sub, font=lf, fill=CREAM)
    if y + 44 > H - 360:
        print(f"warning: text runs into the sticker zone (ends at {y + 44})")
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def render_landscape(spec, img, path, size=(1200, 675)):
    """16:9 winner card for X / Facebook: framed photo left, name + WINS! right, red footer bar."""
    from . import config
    W, H = size
    canvas = _bg(size, seed=12, stops=_stops(spec))
    footer_h = 68
    _photo(canvas, img, (70, 70, 470, H - footer_h - 50), spec["image"].get("crop"), spec["image"].get("focus", 0.2))
    d = ImageDraw.Draw(canvas)
    cx = 520 + (W - 520) / 2
    _pill(d, cx, 58, spec["pill"].upper(), 26)
    y = _shout(canvas, cx, 140, spec["name"], 104, CREAM, W - 560) + 6
    y = _shout(canvas, cx, y, spec["shout"], 150, _shout_color(spec), W - 560) + 16
    d = ImageDraw.Draw(canvas)
    sf = font(30)
    d.text((cx - d.textlength(spec["sub"], font=sf) / 2, y), spec["sub"], font=sf, fill=(255, 255, 255))
    if spec.get("line_landscape"):
        lf = font(26, False)
        t = spec["line_landscape"]
        d.text((cx - d.textlength(t, font=lf) / 2, y + 50), t, font=lf, fill=CREAM)
    d.rectangle([0, H - footer_h, W, H], fill=RED)
    fb, fr = font(24), font(24, False)
    d.text((36, H - footer_h + 21), spec.get("footer_landscape", spec["footer"]).upper(), font=fb, fill=(255, 255, 255))
    d.text((W - 36 - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 21), config.SITE_DISPLAY,
           font=fr, fill=(255, 255, 255))
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "winner-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    img = load_image(spec["image"]["url"])
    render_post(spec, img, os.path.join(out, "post.jpg"))
    render_story(spec, img, os.path.join(out, "story.jpg"))
    if spec.get("landscape"):
        render_landscape(spec, img, os.path.join(out, "landscape.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
