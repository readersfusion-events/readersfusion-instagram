"""Poll 'race' leaderboard post: each contestant's face rides at the end of their bar, the leader gets a crown
and a glow, with a punchy headline, a 'do you agree?' CTA and the ReadersFusion badge.

Spec (JSON):
{
  "slug": "...",
  "kicker": "BIGG BOSS 20 · READERS' POLL",
  "headline": "IT'S NOT EVEN CLOSE.",
  "sub": "Yung DSA has more votes than the next three combined",
  "rows": [{"name": "Yung DSA", "pct": 46.2, "url": "...", "crop": [l,t,r,b]}, ...],   # sorted high -> low
  "footnote": "Unofficial Readers Fusion poll · 251 votes",
  "cta": "DO YOU AGREE?", "cta_sub": "Cast your vote, see the live results",
  "pill": "VOTE NOW · LINK IN BIO",
  "deadline": "Finale Sunday · official voting closes 10 AM IST",
  "colors": {"bg": [16, 14, 22], "gold": [240, 190, 70]},
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.race <spec.json> [out_dir]  ->  post.jpg, caption.txt
"""
import json
import math
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import POST_SIZE, cover, font, load_image
from .mystery import draw_tracked, rf_badge, rf_pill

W, H = POST_SIZE
WHITE = (255, 255, 255)
MUTED = (160, 160, 176)


def _face(r, d):
    im = load_image(r["url"]).convert("RGB")
    if r.get("crop"):
        l, t, rr, b = r["crop"]
        im = im.crop((int(l * im.width), int(t * im.height), int(rr * im.width), int(b * im.height)))
    im = cover(im, (d, d), r.get("focus", 0.4)).convert("RGBA")
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    im.putalpha(m)
    return im


def _crown(d, cx, by, w, col):
    """Simple three-point crown, base centred at (cx, by)."""
    h = w * 0.62
    x0 = cx - w / 2
    pts = [(x0, by), (x0, by - h * 0.55), (x0 + w * 0.25, by - h * 0.25), (cx, by - h), (x0 + w * 0.75, by - h * 0.25),
           (x0 + w, by - h * 0.55), (x0 + w, by)]
    d.polygon(pts, fill=col, outline=(120, 80, 10))
    for px, py in ((x0, by - h * 0.55), (cx, by - h), (x0 + w, by - h * 0.55)):
        d.ellipse([px - 6, py - 6, px + 6, py + 6], fill=(255, 245, 210))


def render_post(spec, path):
    col = spec.get("colors", {})
    bg = tuple(col.get("bg", (16, 14, 22)))
    gold = tuple(col.get("gold", (240, 190, 70)))
    c = Image.new("RGBA", POST_SIZE, bg + (255,))
    # stage glow + sparkles
    glow = Image.new("L", POST_SIZE, 0)
    ImageDraw.Draw(glow).ellipse([-200, -500, W + 200, 520], fill=255)
    c.paste(Image.new("RGBA", POST_SIZE, (120, 40, 140, 255)), (0, 0), glow.filter(ImageFilter.GaussianBlur(170)).point(lambda v: int(v * 0.55)))
    rnd = random.Random(20)
    d = ImageDraw.Draw(c)
    for _ in range(50):
        x, y, r = rnd.uniform(0, W), rnd.uniform(0, H), rnd.choice([1, 1.5, 2, 2.5])
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 230, 180, rnd.randrange(60, 170)))

    draw_tracked(d, W / 2, 56, spec["kicker"].upper(), font(26), gold, 7)
    hf = font(100)
    while d.textlength(spec["headline"], font=hf) > W - 100:
        hf = font(hf.size - 4)
    d.text((W / 2 - d.textlength(spec["headline"], font=hf) / 2, 100), spec["headline"], font=hf, fill=WHITE,
           stroke_width=4, stroke_fill=bg)
    sf = font(34, False)
    d.text((W / 2 - d.textlength(spec["sub"], font=sf) / 2, 100 + hf.size + 22), spec["sub"], font=sf, fill=gold)

    # race rows
    rows = spec["rows"]
    top = 320
    row_h = 136
    lx = 60
    pct_col = 236                # right column reserved for the percentage
    max_len = W - lx - pct_col - 20
    lead = rows[0]["pct"]
    for i, r in enumerate(rows):
        y = top + i * row_h
        is_lead = i == 0
        cy = y + 56
        fd = 124 if is_lead else 100
        bar_len = max(fd + 40, max_len * r["pct"] / lead)
        bar_col = gold if is_lead else (96, 90, 122)
        d.rounded_rectangle([lx, cy - 16, lx + max_len, cy + 16], radius=16, fill=(40, 38, 54))
        if is_lead:
            gl = Image.new("RGBA", POST_SIZE, (0, 0, 0, 0))
            ImageDraw.Draw(gl).rounded_rectangle([lx, cy - 18, lx + bar_len, cy + 18], radius=18, fill=gold + (255,))
            c.alpha_composite(gl.filter(ImageFilter.GaussianBlur(16)))
            d = ImageDraw.Draw(c)
        d.rounded_rectangle([lx, cy - 16, lx + bar_len, cy + 16], radius=16, fill=bar_col)
        # face rides at the end of the bar
        fx = int(lx + bar_len - fd)
        d.ellipse([fx - 6, cy - fd / 2 - 6, fx + fd + 6, cy + fd / 2 + 6], fill=gold if is_lead else (210, 210, 224))
        c.alpha_composite(_face(r, fd), (fx, int(cy - fd / 2)))
        d = ImageDraw.Draw(c)
        if is_lead:
            _crown(d, fx + fd / 2, cy - fd / 2 - 8, 60, gold)
            nf = font(34)
            d.text((lx + 4, cy + 26), r["name"], font=nf, fill=WHITE)
        else:
            nf = font(30)
            d.text((fx + fd + 22, cy - 19), r["name"], font=nf, fill=WHITE)
        pf = font(54 if is_lead else 42)
        pt = f"{r['pct']:g}%"
        d.text((W - 56 - d.textlength(pt, font=pf), cy - pf.size * 0.62), pt, font=pf, fill=gold if is_lead else WHITE)

    y = top + len(rows) * row_h + 4
    ff = font(22, False)
    d.text((W / 2 - d.textlength(spec["footnote"], font=ff) / 2, y), spec["footnote"], font=ff, fill=MUTED)
    y += 50
    cf = font(64)
    d.text((W / 2 - d.textlength(spec["cta"], font=cf) / 2, y), spec["cta"], font=cf, fill=WHITE)
    y += 78
    csf = font(32, False)
    d.text((W / 2 - d.textlength(spec["cta_sub"], font=csf) / 2, y), spec["cta_sub"], font=csf, fill=gold)

    bh = 80
    bw = rf_badge(Image.new("RGBA", (W, 300)), 0, 0, bh)
    pw, ph = rf_pill(ImageDraw.Draw(Image.new("RGBA", (W, 300))), 0, 0, spec["pill"].upper(), 26)
    by = H - bh - 70
    rf_pill(d, 60, by + (bh - ph) / 2, spec["pill"].upper(), 26)
    rf_badge(c, W - 60 - bw, by, bh)
    d = ImageDraw.Draw(c)
    df = font(22, False)
    d.text((W / 2 - d.textlength(spec["deadline"], font=df) / 2, H - 50), spec["deadline"], font=df, fill=MUTED)
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "race-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_post(spec, os.path.join(out, "post.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec["caption"] + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
