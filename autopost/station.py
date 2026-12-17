"""'Next stop' post: a moody, graded hero photo, an enamel railway-station sign naming the place the story goes,
a headline, three 'intel' chips, the ReadersFusion badge and a pill.

Spec (JSON):
{
  "slug": "...",
  "photo": {"url": "...", "crop": [l,t,r,b], "focus": 0.3},
  "kicker": "REACHER · SEASON 5",
  "sign_small": "NEXT STOP", "sign": "MOTHER'S REST",
  "headline": "Reacher's getting off the train.",
  "sub": "Season 5 adapts Lee Child's Make Me.",
  "chips": ["FILMING WRAPPED", "JAY BARUCHEL JOINS", "SEASON 6 RENEWED"],
  "pill": "WHAT WE KNOW · LINK IN BIO",
  "colors": {"bg": [14, 22, 18], "sign": [22, 64, 44], "gold": [226, 184, 72]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.station <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import draw_tracked, rf_badge, rf_pill, serif

W, H = POST_SIZE
WHITE = (255, 255, 255)
CREAM = (238, 230, 210)


def render_post(spec, path):
    col = spec.get("colors", {})
    bg = tuple(col.get("bg", (14, 22, 18)))
    sign_c = tuple(col.get("sign", (22, 64, 44)))
    gold = tuple(col.get("gold", (226, 184, 72)))
    c = Image.new("RGBA", POST_SIZE, bg + (255,))

    # moody photo: desaturated, contrasty, cool-green tint, vignette
    p = spec["photo"]
    im = load_image(p["url"]).convert("RGB")
    if p.get("crop"):
        l, t, r, b = p["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    ph = 900
    im = cover(im, (W, ph), p.get("focus", 0.3))
    im = ImageEnhance.Color(im).enhance(0.35)
    im = ImageEnhance.Contrast(im).enhance(1.25)
    im = Image.blend(im, Image.new("RGB", im.size, (40, 70, 60)), 0.22)
    # keep the face sharp, blur the busy event backdrop around it
    focus_m = Image.new("L", im.size, 0)
    fx, fy = p.get("face_xy", (0.5, 0.35))
    ImageDraw.Draw(focus_m).ellipse([W * fx - 330, ph * fy - 330, W * fx + 330, ph * fy + 420], fill=255)
    focus_m = focus_m.filter(ImageFilter.GaussianBlur(90))
    blurred = ImageEnhance.Brightness(im.filter(ImageFilter.GaussianBlur(16))).enhance(0.55)
    im = Image.composite(im, blurred, focus_m)
    c.alpha_composite(im.convert("RGBA"), (0, 0))
    topband = Image.linear_gradient("L").resize((W, 220)).point(lambda v: int(220 * (1 - v / 255)))
    c.paste(Image.new("RGBA", (W, 220), bg + (255,)), (0, 0), topband)
    vig = Image.new("L", (W, ph), 0)
    ImageDraw.Draw(vig).ellipse([-W * 0.3, -ph * 0.3, W * 1.3, ph * 1.1], fill=255)
    vig = Image.eval(vig.filter(ImageFilter.GaussianBlur(120)), lambda v: 255 - v)
    c.paste(Image.new("RGBA", (W, ph), bg + (255,)), (0, 0), vig.point(lambda v: int(v * 0.85)))
    fade = Image.linear_gradient("L").resize((W, ph)).point(lambda v: int(255 * max(0, (v - 120) / 135) ** 1.2))
    c.paste(Image.new("RGBA", (W, ph), bg + (255,)), (0, 0), fade)
    # film grain
    rnd = random.Random(5)
    gr = Image.new("L", (W // 2, H // 2))
    gr.putdata([rnd.randrange(0, 40) for _ in range(gr.width * gr.height)])
    c.paste(Image.new("RGBA", POST_SIZE, WHITE + (255,)), (0, 0), gr.resize(POST_SIZE).point(lambda v: int(v * 0.35)))
    d = ImageDraw.Draw(c)

    draw_tracked(d, W / 2, 52, spec["kicker"].upper(), font(26), gold, 8)

    # enamel railway sign
    sw, sh = 860, 190
    sx, sy = (W - sw) // 2, 600
    shadow = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(shadow).rounded_rectangle([sx + 10, sy + 18, sx + sw + 10, sy + sh + 18], 26, fill=190)
    c.paste(Image.new("RGBA", POST_SIZE, (0, 0, 0, 255)), (0, 0), shadow.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(c)
    d.rounded_rectangle([sx, sy, sx + sw, sy + sh], 26, fill=sign_c)
    d.rounded_rectangle([sx + 12, sy + 12, sx + sw - 12, sy + sh - 12], 18, outline=CREAM, width=5)
    for bx in (sx + 34, sx + sw - 34):  # rivets
        for by in (sy + 34, sy + sh - 34):
            d.ellipse([bx - 7, by - 7, bx + 7, by + 7], fill=(150, 150, 140))
    draw_tracked(d, W / 2, sy + 30, spec["sign_small"].upper(), font(24), gold, 8)
    sf = serif(84, "Bold")
    st = spec["sign"].upper()
    while d.textlength(st, font=sf) > sw - 120:
        sf = serif(sf.size - 4, "Bold")
    d.text((W / 2 - d.textlength(st, font=sf) / 2, sy + 66), st, font=sf, fill=CREAM)
    d.rounded_rectangle([sx, sy, sx + sw, sy + sh], 26, outline=(0, 0, 0), width=2)

    y = sy + sh + 46
    hf = font(66)
    hl = spec["headline"]
    while d.textlength(hl, font=hf) > W - 120:
        hf = font(hf.size - 2)
    d.text((W / 2 - d.textlength(hl, font=hf) / 2, y), hl, font=hf, fill=WHITE)
    y += int(hf.size * 1.25)
    subf = serif(40, "Regular", italic=True)
    d.text((W / 2 - d.textlength(spec["sub"], font=subf) / 2, y), spec["sub"], font=subf, fill=gold)
    y += 82
    # chips
    cf = font(24)
    chips = spec.get("chips", [])
    widths = [d.textlength(t_, font=cf) + 40 for t_ in chips]
    gap = 16
    x = W / 2 - (sum(widths) + gap * (len(chips) - 1)) / 2
    for t_, w_ in zip(chips, widths):
        d.rounded_rectangle([x, y, x + w_, y + 50], radius=25, outline=gold, width=2, fill=(24, 36, 30))
        d.text((x + 20, y + 12), t_, font=cf, fill=CREAM)
        x += w_ + gap

    bh = 80
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph_ = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 25)
    by = H - bh - 34
    rf_pill(d, 60, by + (bh - ph_) / 2, spec["pill"].upper(), 25)
    rf_badge(c, W - 60 - bw, by, bh)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "station-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
