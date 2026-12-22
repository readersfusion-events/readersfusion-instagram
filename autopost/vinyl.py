"""Elegant golden-era music post (4:5): deep navy, a vinyl record with a gold label behind a gold-framed
portrait, serif type in gold and ivory, thin rules, a details list and the Readers Fusion mark and badge.

Spec (JSON):
{
  "slug": "...",
  "image": {"url": "...", "crop": [l,t,r,b], "focus": 0.3},
  "kicker": "INDIAN IDOL 17",
  "title": ["Rafi.", "Lata.", "Kishore."],
  "italic": "A new season sings for them.",
  "label": "SEASON 17",                      # on the record's centre label
  "details": [["Premieres", "Sat, Jan 2 · 8 PM"], ["Judges", "Shreya & Himesh"], ["Watch", "Sony TV · Sony LIV"]],
  "pill": "EVERYTHING WE KNOW · LINK IN BIO",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.vinyl <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import POST_SIZE, brand_mark, cover, font, load_image
from .mystery import draw_tracked, rf_badge, rf_pill, serif

W, H = POST_SIZE
NAVY = (12, 16, 34)
GOLD = (222, 180, 98)
GOLD_L = (246, 214, 150)
IVORY = (244, 236, 220)


def _bg():
    c = Image.new("RGBA", POST_SIZE, NAVY + (255,))
    glow = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(glow).ellipse([W * 0.25, -H * 0.15, W * 1.35, H * 0.75], fill=255)
    c.paste(Image.new("RGBA", POST_SIZE, (60, 56, 120, 255)), (0, 0), glow.filter(ImageFilter.GaussianBlur(170)).point(lambda v: int(v * 0.6)))
    rnd = random.Random(17)
    d = ImageDraw.Draw(c)
    for _ in range(70):
        x, y, r = rnd.uniform(W * 0.5, W), rnd.uniform(0, H * 0.7), rnd.choice([0.8, 1, 1.5, 2])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 236, 200, rnd.randrange(50, 170)))
    return c


def _vinyl(c, cx, cy, r, label):
    layer = Image.new("RGBA", POST_SIZE, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(14, 14, 18, 255))
    for k in range(int(r * 0.36), int(r * 0.98), 5):  # grooves
        a = 34 if (k // 5) % 2 else 18
        d.ellipse([cx - k, cy - k, cx + k, cy + k], outline=(255, 255, 255, a), width=1)
    # sheen
    sheen = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(sheen).pieslice([cx - r, cy - r, cx + r, cy + r], 200, 240, fill=70)
    ImageDraw.Draw(sheen).pieslice([cx - r, cy - r, cx + r, cy + r], 20, 60, fill=50)
    layer.paste(Image.new("RGBA", POST_SIZE, (255, 255, 255, 255)), (0, 0),
                Image.composite(sheen.filter(ImageFilter.GaussianBlur(18)), Image.new("L", POST_SIZE, 0), layer.split()[3]))
    lr = int(r * 0.33)
    d = ImageDraw.Draw(layer)
    d.ellipse([cx - lr, cy - lr, cx + lr, cy + lr], fill=GOLD + (255,))
    d.ellipse([cx - lr + 8, cy - lr + 8, cx + lr - 8, cy + lr - 8], outline=(150, 108, 40, 255), width=2)
    d.ellipse([cx - 9, cy - 9, cx + 9, cy + 9], fill=NAVY + (255,))
    lf = font(int(lr * 0.2))
    d.text((cx - d.textlength(label, font=lf) / 2, cy + lr * 0.32), label, font=lf, fill=(70, 46, 14, 255))
    sf = serif(int(lr * 0.26), "Bold")
    d.text((cx - d.textlength("Idol", font=sf) / 2, cy - lr * 0.62), "Idol", font=sf, fill=(70, 46, 14, 255))
    sh = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(sh).ellipse([cx - r + 14, cy - r + 22, cx + r + 14, cy + r + 22], fill=200)
    c.paste(Image.new("RGBA", POST_SIZE, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(26)))
    c.alpha_composite(layer)


def _frame(c, img, box, focus):
    x0, y0, x1, y1 = box
    sh = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(sh).rectangle([x0 + 14, y0 + 22, x1 + 14, y1 + 22], fill=200)
    c.paste(Image.new("RGBA", POST_SIZE, (0, 0, 0, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(c)
    d.rectangle([x0 - 14, y0 - 14, x1 + 14, y1 + 14], fill=GOLD)
    d.rectangle([x0 - 6, y0 - 6, x1 + 6, y1 + 6], outline=(150, 108, 40), width=2)
    c.paste(cover(img, (x1 - x0, y1 - y0), focus), (x0, y0))


def render_post(spec, path):
    c = _bg()
    # vinyl behind, frame in front (right side)
    _vinyl(c, 800, 500, 340, spec.get("label", ""))
    im = load_image(spec["image"]["url"]).convert("RGB")
    if spec["image"].get("crop"):
        l, t, r, b = spec["image"]["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    _frame(c, im, (560, 220, 965, 940), spec["image"].get("focus", 0.3))
    brand_mark(c, (64, 54), 32)
    d = ImageDraw.Draw(c)

    x = 64
    y = 240
    kf = font(26)
    d.text((x, y), spec["kicker"].upper(), font=kf, fill=GOLD)
    d.line([(x, y + 48), (x + 90, y + 48)], fill=GOLD, width=3)
    y += 80
    tf = serif(106, "Bold")
    for ln in spec["title"]:
        d.text((x, y), ln, font=tf, fill=IVORY)
        y += 116
    itf = serif(40, "Regular", italic=True)
    for ln in _wrap(d, spec["italic"], itf, 460):
        d.text((x, y + 6), ln, font=itf, fill=GOLD_L)
        y += 52
    # details list across the bottom
    y = 1010
    d.line([(64, y), (W - 64, y)], fill=GOLD + (140,), width=1)
    cols = spec["details"]
    cw = (W - 128) / len(cols)
    for i, (k, v) in enumerate(cols):
        cx = 64 + cw * i
        d.text((cx, y + 26), k.upper(), font=font(20), fill=GOLD)
        vf = font(30)
        while d.textlength(v, font=vf) > cw - 20 and vf.size > 20:
            vf = font(vf.size - 1)
        d.text((cx, y + 58), v, font=vf, fill=IVORY)
        if i:
            d.line([(cx - 16, y + 24), (cx - 16, y + 100)], fill=GOLD + (90,), width=1)
    d.line([(64, y + 124), (W - 64, y + 124)], fill=GOLD + (140,), width=1)

    bh = 80
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 25)
    by = H - bh - 44
    rf_pill(d, 64, by + (bh - ph) / 2, spec["pill"].upper(), 25)
    rf_badge(c, W - 64 - bw, by, bh)
    c.convert("RGB").save(path, "JPEG", quality=94)


def _wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w_ in text.split():
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    return lines + [cur]


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "vinyl-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
