"""Epic 'versus' film banner: hero on the left in sunrise gold with rays, rival on the right in crimson fire with
embers, a glowing arrow splitting them, a big gold serif title, a call-out line and the ReadersFusion badge.

Spec (JSON):
{
  "slug": "...",
  "kicker": "NOW STREAMING ON JIOHOTSTAR",
  "left":  {"url": "...", "crop": [l,t,r,b], "role": "RAMA",   "name": "Ranbir Kapoor"},
  "right": {"url": "...", "crop": [l,t,r,b], "role": "RAVANA", "name": "Yash"},
  "title": "RAMAYANA", "subtitle": "PART 1 · EXTENDED EDITION",
  "callout": "Free on your plan? Know the rental details →",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.epic <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import draw_tracked, rf_badge, serif

W, H = POST_SIZE
GOLD = (255, 200, 90)
GOLD_DEEP = (214, 148, 40)
CRIMSON = (200, 24, 36)
NIGHT = (14, 8, 20)
WHITE = (255, 255, 255)


def _img(p):
    im = load_image(p["url"]).convert("RGB")
    if p.get("crop"):
        l, t, r, b = p["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
    return im


def _grade(im, tint, amount=0.45, contrast=1.15):
    im = ImageEnhance.Contrast(ImageEnhance.Color(im).enhance(0.8)).enhance(contrast)
    return Image.blend(im, ImageChops.multiply(im, Image.new("RGB", im.size, tint)), amount)


def _side_mask(size, side):
    """Opaque toward the outer edge, fading toward the centre split and the bottom."""
    w, h = size
    hx = Image.linear_gradient("L").rotate(90 if side == "left" else -90).resize(size)
    hx = hx.point(lambda v: int(255 * min(1, (v / 255) * 1.9)))
    vy = Image.linear_gradient("L").resize(size).point(lambda v: int(255 * min(1, (1 - v / 255) * 2.2)))
    top = Image.linear_gradient("L").resize(size).point(lambda v: int(255 * min(1, (v / 255) * 6)))
    return ImageChops.multiply(ImageChops.multiply(hx, vy), top)


def render_post(spec, path):
    c = Image.new("RGBA", POST_SIZE, NIGHT + (255,))
    # left: sunrise glow + rays
    glow = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(glow).ellipse([-260, 40, 640, 900], fill=255)
    c.paste(Image.new("RGBA", POST_SIZE, (255, 150, 40, 255)), (0, 0), glow.filter(ImageFilter.GaussianBlur(140)).point(lambda v: int(v * 0.75)))
    rays = Image.new("L", POST_SIZE, 0)
    rd = ImageDraw.Draw(rays)
    ox, oy = 250, 380
    for i in range(0, 36, 2):
        a0, a1 = 2 * math.pi * i / 36, 2 * math.pi * (i + 1) / 36
        rd.polygon([(ox, oy), (ox + 1400 * math.cos(a0), oy + 1400 * math.sin(a0)),
                    (ox + 1400 * math.cos(a1), oy + 1400 * math.sin(a1))], fill=40)
    half = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(half).rectangle([0, 0, W // 2 + 40, H], fill=255)
    c.paste(Image.new("RGBA", POST_SIZE, (255, 214, 140, 255)), (0, 0),
            ImageChops.multiply(rays.filter(ImageFilter.GaussianBlur(4)), half.filter(ImageFilter.GaussianBlur(80))))
    # right: crimson fire glow
    fire = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(fire).ellipse([520, 200, 1400, 1100], fill=255)
    c.paste(Image.new("RGBA", POST_SIZE, CRIMSON + (255,)), (0, 0), fire.filter(ImageFilter.GaussianBlur(150)).point(lambda v: int(v * 0.8)))

    # faces
    fw, fh = 620, 820
    L = _grade(cover(_img(spec["left"]), (fw, fh), 0.3), (255, 196, 120), 0.35)
    R = _grade(cover(_img(spec["right"]), (fw, fh), 0.3), (255, 90, 80), 0.45)
    c.paste(L.convert("RGBA"), (-40, 90), _side_mask((fw, fh), "left"))
    c.paste(R.convert("RGBA"), (W - fw + 40, 90), _side_mask((fw, fh), "right"))

    # embers on the right, dust of light on the left
    rnd = random.Random(17)
    sp = Image.new("RGBA", POST_SIZE, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sp)
    for _ in range(90):
        x, y, r = rnd.uniform(W * 0.55, W), rnd.uniform(150, 1000), rnd.choice([1.5, 2, 3, 4])
        sd.ellipse([x - r, y - r * 1.5, x + r, y + r * 1.5], fill=(255, rnd.randrange(80, 170), 40, rnd.randrange(120, 230)))
    for _ in range(60):
        x, y, r = rnd.uniform(0, W * 0.45), rnd.uniform(120, 900), rnd.choice([1, 1.5, 2])
        sd.ellipse([x - r, y - r, x + r, y + r], fill=(255, 240, 200, rnd.randrange(80, 200)))
    c.alpha_composite(sp.filter(ImageFilter.GaussianBlur(1.2)))
    c.alpha_composite(sp)

    # glowing arrow down the split, slightly diagonal
    ar = Image.new("RGBA", POST_SIZE, (0, 0, 0, 0))
    ad = ImageDraw.Draw(ar)
    x0, y0, x1, y1 = 470, 960, 610, 120
    ad.line([(x0, y0), (x1, y1)], fill=GOLD + (255,), width=8)
    ang = math.atan2(y1 - y0, x1 - x0)
    tip = (x1, y1)
    for s in (-1, 1):  # arrowhead
        a = ang + math.pi + s * 0.42
        ad.line([tip, (x1 + 46 * math.cos(a), y1 + 46 * math.sin(a))], fill=GOLD + (255,), width=8)
    for k in range(3):  # fletching at the tail
        bx, by = x0 + (x1 - x0) * 0.03 * k, y0 + (y1 - y0) * 0.03 * k
        for s in (-1, 1):
            a = ang + math.pi + s * 0.6
            ad.line([(bx, by), (bx + 34 * math.cos(a), by + 34 * math.sin(a))], fill=GOLD + (230,), width=4)
    c.alpha_composite(ar.filter(ImageFilter.GaussianBlur(14)))
    c.alpha_composite(ar.filter(ImageFilter.GaussianBlur(5)))
    c.alpha_composite(ar)

    # bottom fade for the title
    fade = Image.linear_gradient("L").resize(POST_SIZE).point(lambda v: int(255 * max(0, (v - 150) / 105) ** 1.1))
    c.paste(Image.new("RGBA", POST_SIZE, NIGHT + (255,)), (0, 0), fade)
    d = ImageDraw.Draw(c)

    # top kicker
    draw_tracked(d, W / 2, 46, spec["kicker"].upper(), font(26), WHITE, 6)
    # role labels
    for side, x, col in (("left", 150, GOLD), ("right", W - 150, (255, 120, 110))):
        p = spec[side]
        draw_tracked(d, x, 860, p["role"].upper(), font(40), col, 10)
        draw_tracked(d, x, 912, p["name"].upper(), font(20, False), WHITE, 4)

    # title with glow
    tl = Image.new("RGBA", POST_SIZE, (0, 0, 0, 0))
    td = ImageDraw.Draw(tl)
    tf = serif(150, "Black")
    tw = td.textlength(spec["title"], font=tf)
    while tw > W - 90:
        tf = serif(tf.size - 6, "Black")
        tw = td.textlength(spec["title"], font=tf)
    ty = 950
    td.text((W / 2 - tw / 2, ty), spec["title"], font=tf, fill=GOLD + (255,))
    c.alpha_composite(tl.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(c)
    d.text((W / 2 - tw / 2, ty + 4), spec["title"], font=tf, fill=(110, 50, 10))
    d.text((W / 2 - tw / 2, ty), spec["title"], font=tf, fill=GOLD)
    sub_y = ty + int(tf.size * 1.08)
    draw_tracked(d, W / 2, sub_y, spec["subtitle"].upper(), font(28), WHITE, 9)

    # call-out band
    cf = font(32)
    txt = spec["callout"]
    cw = d.textlength(txt, font=cf) + 70
    cy = sub_y + 66
    d.rounded_rectangle([W / 2 - cw / 2, cy, W / 2 + cw / 2, cy + 64], radius=32, fill=GOLD)
    d.text((W / 2 - cw / 2 + 35, cy + 13), txt, font=cf, fill=NIGHT)

    bh = 70
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    rf_badge(c, int(W / 2 - bw / 2), H - bh - 30, bh)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "epic-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
