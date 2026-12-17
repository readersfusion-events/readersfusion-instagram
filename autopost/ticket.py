"""'Golden ticket' post: title, a hero face with two side faces, and a big movie ticket whose key detail is
hidden under a silver 'scratch card' patch, so readers go to the website for it.

Spec (JSON):
{
  "slug": "...",
  "kicker": "STREAMING NOW ON JIOHOTSTAR",
  "title": ["RAMAYANA", "PART 1"],
  "faces": [{"url": "...", "name": "Ranbir"}, {"url": "...", "name": "Sai Pallavi"}, {"url": "...", "name": "Yash"}],
  "stub": ["ADMIT ONE", "RENTAL"],
  "ticket_top": "NOT FREE WITH YOUR PLAN",
  "ticket_label": "RENT PRICE",
  "ticket_hidden": "₹ ???",
  "scratch_note": "Revealed on our website",
  "pill": "PRICE & HOW TO WATCH · LINK IN BIO",
  "colors": {"bg1": [52, 16, 92], "bg2": [150, 28, 110], "gold": [255, 208, 64]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.ticket <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import rf_badge, rf_pill

WHITE = (255, 255, 255)
INK = (60, 14, 40)


def _bg(size, c1, c2):
    W, H = size
    g = Image.linear_gradient("L").resize(size)  # top -> bottom
    bg = Image.composite(Image.new("RGB", size, c2), Image.new("RGB", size, c1), g).convert("RGBA")
    # soft spotlight + stars
    spot = Image.new("L", size, 0)
    ImageDraw.Draw(spot).ellipse([W * 0.35, -H * 0.2, W * 1.25, H * 0.6], fill=255)
    bg.paste(Image.new("RGBA", size, (255, 120, 200, 255)), (0, 0), spot.filter(ImageFilter.GaussianBlur(150)).point(lambda v: int(v * 0.35)))
    d = ImageDraw.Draw(bg)
    rnd = random.Random(8)
    for _ in range(26):
        x, y, s = rnd.uniform(20, W - 20), rnd.uniform(20, H - 20), rnd.uniform(6, 14)
        pts = []
        import math
        for k in range(10):
            r = s if k % 2 == 0 else s * 0.45
            a = math.pi / 2 + k * math.pi / 5
            pts.append((x + r * math.cos(a), y - r * math.sin(a)))
        d.polygon(pts, fill=(255, 214, 120, rnd.randrange(70, 170)))
    return bg


def _circle_face(c, img, cx, cy, r, ring):
    d = ImageDraw.Draw(c)
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=ring)
    im = cover(img, (2 * r, 2 * r), 0.25).convert("RGBA")
    m = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(m).ellipse([0, 0, 2 * r - 1, 2 * r - 1], fill=255)
    im.putalpha(m)
    c.alpha_composite(im, (int(cx - r), int(cy - r)))


def _outlined(d, xy, text, f, fill, stroke=INK, sw=6):
    d.text((xy[0] + 5, xy[1] + 6), text, font=f, fill=stroke, stroke_width=sw, stroke_fill=stroke)
    d.text(xy, text, font=f, fill=fill, stroke_width=sw, stroke_fill=stroke)


def _ticket(c, box, spec, gold):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    t = Image.new("RGBA", c.size, (0, 0, 0, 0))
    td = ImageDraw.Draw(t)
    # shadow
    sh = Image.new("L", c.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 10, y0 + 16, x1 + 10, y1 + 16], 28, fill=160)
    c.paste(Image.new("RGBA", c.size, (30, 6, 30, 255)), (0, 0), sh.filter(ImageFilter.GaussianBlur(16)))
    td.rounded_rectangle([x0, y0, x1, y1], 28, fill=gold + (255,))
    td.rounded_rectangle([x0 + 14, y0 + 14, x1 - 14, y1 - 14], 20, outline=(196, 140, 20, 255), width=3)
    # notches + perforation between stub and body
    sx = x0 + int(w * 0.24)
    for cy in (y0, y1):
        td.ellipse([sx - 26, cy - 26, sx + 26, cy + 26], fill=(0, 0, 0, 0))
    for yy in range(y0 + 34, y1 - 30, 22):
        td.line([(sx, yy), (sx, yy + 11)], fill=(150, 100, 10, 255), width=4)
    c.alpha_composite(t)
    d = ImageDraw.Draw(c)
    # stub: star + two lines
    import math
    scx, scy, s = x0 + (sx - x0) / 2, y0 + h * 0.36, 44
    pts = [(scx + (s if k % 2 == 0 else s * 0.45) * math.cos(math.pi / 2 + k * math.pi / 5),
            scy - (s if k % 2 == 0 else s * 0.45) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]
    d.polygon(pts, fill=(170, 30, 90))
    for i, line in enumerate(spec.get("stub", [])):
        f = font(24)
        d.text((scx - d.textlength(line, font=f) / 2, y0 + h * 0.6 + i * 34), line, font=f, fill=INK)
    # body
    bx0, bx1 = sx + 40, x1 - 44
    bcx = (bx0 + bx1) / 2
    tf = font(34)
    d.text((bcx - d.textlength(spec["ticket_top"], font=tf) / 2, y0 + 40), spec["ticket_top"], font=tf, fill=(170, 30, 90))
    lf = font(30)
    d.text((bcx - d.textlength(spec["ticket_label"], font=lf) / 2, y0 + 96), spec["ticket_label"], font=lf, fill=INK)
    # silver scratch patch with the hidden value
    pw, ph = bx1 - bx0 - 40, 120
    px0, py0 = bcx - pw / 2, y0 + 140
    patch = Image.new("RGBA", (int(pw), ph), (0, 0, 0, 0))
    pd = ImageDraw.Draw(patch)
    for i in range(ph):  # brushed metal gradient
        v = int(178 + 50 * (1 - abs(i - ph / 2) / (ph / 2)))
        pd.line([(0, i), (pw, i)], fill=(v, v, v + 6, 255))
    rnd = random.Random(3)
    for _ in range(260):
        x, y = rnd.uniform(0, pw), rnd.uniform(0, ph)
        pd.line([(x, y), (x + rnd.uniform(6, 22), y + rnd.uniform(-2, 2))], fill=(255, 255, 255, rnd.randrange(30, 90)), width=1)
    m = Image.new("L", patch.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, pw - 1, ph - 1], 18, fill=255)
    patch.putalpha(m)
    c.alpha_composite(patch, (int(px0), int(py0)))
    d = ImageDraw.Draw(c)
    hf = font(84)
    hv = spec["ticket_hidden"]
    d.text((bcx - d.textlength(hv, font=hf) / 2, py0 + 12), hv, font=hf, fill=(70, 70, 80))
    nf = font(24, False)
    note = spec.get("scratch_note", "")
    d.text((bcx - d.textlength(note, font=nf) / 2, py0 + ph + 12), note, font=nf, fill=INK)


def render_post(spec, path):
    W, H = POST_SIZE
    col = spec.get("colors", {})
    gold = tuple(col.get("gold", (255, 208, 64)))
    c = _bg(POST_SIZE, tuple(col.get("bg1", (52, 16, 92))), tuple(col.get("bg2", (150, 28, 110))))
    d = ImageDraw.Draw(c)
    x = 64
    d.text((x, 60), spec["kicker"].upper(), font=font(34), fill=WHITE, stroke_width=3, stroke_fill=INK)
    y = 118
    for line in spec["title"]:
        f = font(116)
        _outlined(d, (x, y), line, f, gold)
        y += 126
    if spec.get("sub"):
        sf = font(38)
        d.text((x, y + 4), spec["sub"], font=sf, fill=WHITE, stroke_width=3, stroke_fill=INK)
    # faces in a row: hero in the middle, bigger
    faces = spec["faces"]

    def face_img(f):
        im = load_image(f["url"])
        if f.get("crop"):
            l, t, r, b = f["crop"]
            im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
        return im
    order = [(1, 300, 112), (2, 780, 112), (0, 540, 138)]  # sides first, hero drawn last on top
    for idx, cx, r in order:
        if idx < len(faces):
            _circle_face(c, face_img(faces[idx]), cx, 580, r, gold)
    _ticket(c, (60, 760, W - 60, 1110), spec, gold)
    d = ImageDraw.Draw(c)
    bh = 86
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 26)
    by = H - bh - 44
    rf_pill(d, x, by + (bh - ph) / 2, spec["pill"].upper(), 26)
    rf_badge(c, W - x - bw, by, bh)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "ticket-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
