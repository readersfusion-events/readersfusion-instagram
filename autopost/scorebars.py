"""Score-comparison post: a hero photo on top, then horizontal score bars that compare one title against others
(e.g. Rotten Tomatoes critics scores), a teaser line, the ReadersFusion badge and a pill.

Spec (JSON):
{
  "slug": "...",
  "photo": {"url": "...", "focus": 0.25},
  "kicker": "AVENGERS: DOOMSDAY · THE REVIEWS ARE IN",
  "headline": "Critics are split.",
  "bars_label": "ROTTEN TOMATOES · CRITICS",
  "bars": [{"name": "Doomsday", "value": 50, "highlight": true}, {"name": "Infinity War", "value": 85}, ...],
  "teaser": "But critics agree on one thing…",
  "pill": "WHAT CRITICS SAY · LINK IN BIO",
  "colors": {"bg": [16, 20, 38], "accent": [255, 204, 0]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.scorebars <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import os
import sys

from PIL import Image, ImageDraw

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import rf_badge, rf_pill

WHITE = (255, 255, 255)
MUTED = (150, 156, 176)


def render_post(spec, path):
    W, H = POST_SIZE
    col = spec.get("colors", {})
    bg = tuple(col.get("bg", (16, 20, 38)))
    acc = tuple(col.get("accent", (255, 204, 0)))
    canvas = Image.new("RGBA", POST_SIZE, bg + (255,))

    ph = spec.get("photo_height", 600)
    if spec.get("photos"):  # several portraits side by side, thin dark gaps between
        n = len(spec["photos"])
        gap = 6
        cw = (W - gap * (n - 1)) // n
        for i, p in enumerate(spec["photos"]):
            tile = cover(load_image(p["url"]), (cw, ph), p.get("focus", 0.2)).convert("RGBA")
            canvas.alpha_composite(tile, (i * (cw + gap), 0))
    else:
        img = load_image(spec["photo"]["url"])
        if spec["photo"].get("crop"):
            l, t, r, b = spec["photo"]["crop"]
            img = img.crop((int(l * img.width), int(t * img.height), int(r * img.width), int(b * img.height)))
        canvas.alpha_composite(cover(img, (W, ph), spec["photo"].get("focus", 0.25)).convert("RGBA"), (0, 0))
    fade = Image.linear_gradient("L").resize((W, ph)).point(lambda v: int(255 * max(0, (v - 110) / 145) ** 1.3))
    canvas.paste(Image.new("RGBA", (W, ph), bg + (255,)), (0, 0), fade)
    d = ImageDraw.Draw(canvas)

    x = 64
    y = ph - 210
    kf = font(28)
    kw = d.textlength(spec["kicker"].upper(), font=kf) + 44
    d.rounded_rectangle([x, y, x + kw, y + 54], radius=27, fill=acc)
    d.text((x + 22, y + 11), spec["kicker"].upper(), font=kf, fill=bg)
    y += 76
    hf = font(96)
    while d.textlength(spec["headline"], font=hf) > W - 2 * x:
        hf = font(hf.size - 4)
    d.text((x, y), spec["headline"], font=hf, fill=WHITE)
    y += int(hf.size * 1.25)

    # bars
    d.text((x, y), spec.get("bars_label", "").upper(), font=font(24), fill=MUTED)
    y += 46
    bar_x0 = x + 270
    bar_w = W - x - bar_x0 - 110
    for b in spec["bars"]:
        hi = b.get("highlight")
        nf = font(36 if hi else 32, bold=bool(hi))
        d.text((x, y + 6), b["name"], font=nf, fill=WHITE if hi else MUTED)
        d.rounded_rectangle([bar_x0, y + 8, bar_x0 + bar_w, y + 46], radius=19, fill=(40, 46, 70))
        fill_w = max(40, int(bar_w * b["value"] / 100))
        d.rounded_rectangle([bar_x0, y + 8, bar_x0 + fill_w, y + 46], radius=19, fill=acc if hi else (110, 118, 146))
        vf = font(40 if hi else 34)
        d.text((bar_x0 + bar_w + 20, y + 2), f"{b['value']}%", font=vf, fill=acc if hi else WHITE)
        y += 70

    y += 18
    tf = font(40, False)
    d.text((x, y), spec["teaser"], font=tf, fill=WHITE)

    bh = 86
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph_ = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 26)
    by = H - bh - 46
    rf_pill(d, x, by + (bh - ph_) / 2, spec["pill"].upper(), 26)
    rf_badge(canvas, W - x - bw, by, bh)
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "scorebars-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
