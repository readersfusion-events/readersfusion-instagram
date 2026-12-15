"""Countdown-timer post: a glowing timer ring with one big number in the middle, on a stage-light background.
Made for deadlines (a one-time voting window, a premiere, a finale), not for showing contestants.

Spec (JSON):
{
  "slug": "...",
  "kicker": "INDIAN IDOL LEGENDS RETURN",
  "headline": "YOUR ONE SHOT TO VOTE",
  "date_pill": "SUNDAY · DECEMBER 20",
  "number": "4", "unit": "HOURS", "under": "ONE WINDOW ONLY",
  "line": "6 jodis. 1 trophy. Miss it, and it's gone.",
  "pill": "HOW TO VOTE · LINK IN BIO",
  "colors": {"bg": [14, 12, 34], "accent": [64, 214, 214], "accent2": [168, 92, 255]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.countdown <spec.json> [out_dir]  ->  post.jpg, story.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from .creatives import POST_SIZE, font
from .mystery import RF_CREAM, draw_tracked, rf_badge, rf_pill

WHITE = (255, 255, 255)


def _stage(size, bg, accent, accent2):
    W, H = size
    canvas = Image.new("RGBA", size, bg + (255,))
    # two crossing stage beams from the top corners
    for x0, col in ((-0.1, accent2), (1.1, accent)):
        beam = Image.new("L", size, 0)
        ImageDraw.Draw(beam).polygon([(W * x0 - 40, -20), (W * x0 + 40, -20), (W * 0.5 + (W * 0.32 if x0 < 0 else -W * 0.32), H),
                                      (W * 0.5 + (W * 0.02 if x0 < 0 else -W * 0.02), H)], fill=255)
        beam = beam.filter(ImageFilter.GaussianBlur(60))
        fall = Image.linear_gradient("L").resize(size).point(lambda v: int(120 * (1 - v / 255) ** 1.2))
        canvas.paste(Image.new("RGBA", size, col + (255,)), (0, 0), ImageChops.multiply(beam, fall))
    # sparkles
    rnd = random.Random(12)
    d = ImageDraw.Draw(canvas)
    for _ in range(70):
        x, y, r = rnd.choice([rnd.uniform(0, W * 0.12), rnd.uniform(W * 0.88, W)]), rnd.uniform(0, H), \
            rnd.choice([1, 1, 1.5, 2, 3])
        a = rnd.randrange(60, 200)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    for _ in range(9):  # a few four-point stars
        x, y, s = rnd.choice([rnd.uniform(30, W * 0.1), rnd.uniform(W * 0.9, W - 30)]), rnd.uniform(40, H - 40), \
            rnd.uniform(6, 13)
        d.polygon([(x, y - s * 2), (x + s * 0.4, y - s * 0.4), (x + s * 2, y), (x + s * 0.4, y + s * 0.4),
                   (x, y + s * 2), (x - s * 0.4, y + s * 0.4), (x - s * 2, y), (x - s * 0.4, y - s * 0.4)],
                  fill=(255, 255, 255, 170))
    return canvas


def _ring(canvas, cx, cy, r, accent, accent2, frac=0.84):
    """Timer ring: ticks, a glowing gradient arc covering `frac` of the circle, an end dot."""
    W, H = canvas.size
    track = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(track)
    # dark track + tick marks (on an overlay, so their alpha blends instead of replacing pixels)
    d.ellipse([cx - r - 17, cy - r - 17, cx + r + 17, cy + r + 17], outline=(255, 255, 255, 26), width=34)
    for i in range(60):
        a = 2 * math.pi * i / 60 - math.pi / 2
        r0, r1 = r + 34, r + (54 if i % 5 == 0 else 44)
        d.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r1 * math.cos(a), cy + r1 * math.sin(a))],
               fill=(255, 255, 255, 150 if i % 5 == 0 else 70), width=4 if i % 5 == 0 else 2)
    canvas.alpha_composite(track)
    # arc as many short segments, colour shifting accent2 -> accent
    arc = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ad = ImageDraw.Draw(arc)
    steps = 240
    end = frac * 360
    for k in range(steps):
        t = k / steps
        a0 = -90 + end * t
        a1 = -90 + end * (k + 1.4) / steps
        col = tuple(int(c2 + (c1 - c2) * t) for c1, c2 in zip(accent, accent2))
        ad.arc([cx - r - 15, cy - r - 15, cx + r + 15, cy + r + 15], a0, a1, fill=col + (255,), width=30)
    glow = arc.filter(ImageFilter.GaussianBlur(22))
    canvas.alpha_composite(glow)
    canvas.alpha_composite(glow)
    canvas.alpha_composite(arc)
    ea = math.radians(-90 + end)
    ex, ey = cx + r * math.cos(ea), cy + r * math.sin(ea)
    d = ImageDraw.Draw(canvas)
    d.ellipse([ex - 26, ey - 26, ex + 26, ey + 26], fill=WHITE, outline=accent, width=6)


def render_post(spec, path):
    W, H = POST_SIZE
    cx = W // 2
    col = spec.get("colors", {})
    bg = tuple(col.get("bg", (14, 12, 34)))
    accent = tuple(col.get("accent", (64, 214, 214)))
    accent2 = tuple(col.get("accent2", (168, 92, 255)))
    canvas = _stage(POST_SIZE, bg, accent, accent2)
    d = ImageDraw.Draw(canvas)

    draw_tracked(d, cx, 62, spec["kicker"].upper(), font(26), RF_CREAM, 6)
    hf = font(76)
    while d.textlength(spec["headline"], font=hf) > W - 110:
        hf = font(hf.size - 2)
    d.text((cx - d.textlength(spec["headline"], font=hf) / 2, 112), spec["headline"], font=hf, fill=WHITE)
    # date pill
    pf = font(30)
    pw = d.textlength(spec["date_pill"], font=pf) + 60
    d.rounded_rectangle([cx - pw / 2, 222, cx + pw / 2, 282], radius=30, fill=accent)
    d.text((cx - pw / 2 + 30, 236), spec["date_pill"], font=pf, fill=bg)

    cy, r = 655, 268
    _ring(canvas, cx, cy, r, accent, accent2)
    d = ImageDraw.Draw(canvas)
    nf = font(300)
    bb = nf.getbbox(spec["number"])
    d.text((cx - (bb[0] + bb[2]) / 2, cy - 70 - (bb[1] + bb[3]) / 2), spec["number"], font=nf, fill=WHITE)
    draw_tracked(d, cx, cy + 92, spec["unit"].upper(), font(48), accent, 14)
    draw_tracked(d, cx, cy + 160, spec["under"].upper(), font(22), RF_CREAM, 6)

    lf = font(36, False)
    d.text((cx - d.textlength(spec["line"], font=lf) / 2, 1012), spec["line"], font=lf, fill=RF_CREAM)

    bh = 86
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 27)
    gap = 24
    x = cx - (pw + gap + bw) / 2
    by = H - bh - 60
    rf_pill(d, x, by + (bh - ph) / 2, spec["pill"].upper(), 27)
    rf_badge(canvas, int(x + pw + gap), by, bh)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def _photo_wash(canvas, photos, opacity):
    """Contestant photos as a faint full-bleed grid behind everything (2 columns x 3 rows)."""
    from .creatives import cover, load_image
    W, H = canvas.size
    cols = 2
    rows = (len(photos) + cols - 1) // cols
    cw, ch = W // cols, H // rows
    layer = Image.new("RGB", canvas.size, (0, 0, 0))
    for i, p in enumerate(photos):
        img = load_image(p["url"])
        if p.get("crop"):
            l, t, r, b = p["crop"]
            img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
        layer.paste(cover(img, (cw, ch), p.get("focus", 0.3)), ((i % cols) * cw, (i // cols) * ch))
    layer = layer.filter(ImageFilter.GaussianBlur(2.5))
    layer = layer.convert("L").convert("RGBA")  # monochrome, so the stage colours stay in charge
    layer.putalpha(int(255 * opacity))
    canvas.alpha_composite(layer)
    # keep the centre (ring + text) calm
    calm = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(calm).ellipse([-W * 0.2, H * 0.08, W * 1.2, H * 0.78], fill=150)
    canvas.paste(Image.new("RGBA", canvas.size, (14, 12, 34, 255)), (0, 0), calm.filter(ImageFilter.GaussianBlur(120)))


def render_story(spec, path):
    """9:16 version: badge on top, bigger ring, CTA, bottom ~380px left clear for the link sticker."""
    from .creatives import TALL_SIZE
    W, H = TALL_SIZE
    cx = W // 2
    col = spec.get("colors", {})
    bg = tuple(col.get("bg", (14, 12, 34)))
    accent = tuple(col.get("accent", (64, 214, 214)))
    accent2 = tuple(col.get("accent2", (168, 92, 255)))
    canvas = _stage(TALL_SIZE, bg, accent, accent2)
    if spec.get("bg_photos"):
        _photo_wash(canvas, spec["bg_photos"], spec.get("bg_opacity", 0.2))
    bh = 80
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    rf_badge(canvas, int(cx - bw / 2), 110, bh)
    d = ImageDraw.Draw(canvas)

    draw_tracked(d, cx, 236, spec["kicker"].upper(), font(28), RF_CREAM, 6)
    hf = font(84)
    while d.textlength(spec["headline"], font=hf) > W - 100:
        hf = font(hf.size - 2)
    d.text((cx - d.textlength(spec["headline"], font=hf) / 2, 290), spec["headline"], font=hf, fill=WHITE)
    pf = font(34)
    pw = d.textlength(spec["date_pill"], font=pf) + 64
    d.rounded_rectangle([cx - pw / 2, 412, cx + pw / 2, 480], radius=34, fill=accent)
    d.text((cx - pw / 2 + 32, 427), spec["date_pill"], font=pf, fill=bg)

    cy, r = 830, 285
    _ring(canvas, cx, cy, r, accent, accent2)
    d = ImageDraw.Draw(canvas)
    nf = font(320)
    bb = nf.getbbox(spec["number"])
    d.text((cx - (bb[0] + bb[2]) / 2, cy - 74 - (bb[1] + bb[3]) / 2), spec["number"], font=nf, fill=WHITE)
    draw_tracked(d, cx, cy + 98, spec["unit"].upper(), font(52), accent, 14)
    draw_tracked(d, cx, cy + 170, spec["under"].upper(), font(24), RF_CREAM, 6)

    lf = font(38, False)
    d.text((cx - d.textlength(spec["line"], font=lf) / 2, 1205), spec["line"], font=lf, fill=RF_CREAM)
    cta = spec.get("story_cta", "How to vote before Sunday")
    cf = font(48)
    d.text((cx - d.textlength(cta, font=cf) / 2, 1300), cta, font=cf, fill=WHITE)
    sub = spec.get("story_cta_sub", "Tap the link below") + ("  ↓" if spec.get("story_cta_arrow", True) else "")
    sf = font(36, False)
    d.text((cx - d.textlength(sub, font=sf) / 2, 1368), sub, font=sf, fill=accent)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "countdown-" + spec["slug"])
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
