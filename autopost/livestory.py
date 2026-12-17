"""'Live' story (9:16) for finale nights: LIVE pill, big question, a row of faces with status chips
(e.g. OUT 4-1, IMMUNITY), a few confirmed updates, and a CTA with the bottom kept clear for the link sticker.

Spec (JSON):
{
  "slug": "...", "img_base": "...", "images": {"key": "path", ...},
  "live_label": "FINALE NIGHT · LIVE",
  "question": "WHO WON SURVIVOR 51?",
  "players": [{"key": "sharonda", "name": "Sharonda", "status": "", "out": false}, ...],
  "updates": ["Mike Pinsky voted out, 4-1", ...],
  "cta": "Live updates", "cta_sub": "Tap the link below",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.livestory <spec.json> [out_dir]  ->  story.jpg, caption.txt
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .creatives import TALL_SIZE, cover, font, load_image
from .mystery import rf_badge

W, H = TALL_SIZE
BG = (10, 14, 18)
TORCH = (244, 138, 38)
GOLD = (240, 196, 92)
RED = (230, 40, 50)
WHITE = (255, 255, 255)


def _face(spec, key):
    im = load_image(spec["img_base"] + spec["images"][key]).convert("RGB")
    return im.crop((0, 0, im.width, int(im.height * spec.get("face_crop", 0.535))))


def _circle(img, d, grey=False):
    im = cover(img, (d, d), 0.25)
    if grey:
        im = ImageOps.grayscale(im).convert("RGB")
    im = im.convert("RGBA")
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    im.putalpha(m)
    return im


def render_story(spec, path):
    c = Image.new("RGBA", TALL_SIZE, BG + (255,))
    bgimg = load_image(spec["img_base"] + spec["images"][spec.get("bg", "group")]).convert("RGB")
    bg = cover(bgimg, TALL_SIZE, 0.4).filter(ImageFilter.GaussianBlur(30)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", TALL_SIZE, BG + (200,)))
    c.alpha_composite(bg)
    glow = Image.new("L", TALL_SIZE, 0)
    ImageDraw.Draw(glow).ellipse([-200, -300, W + 200, 900], fill=255)
    c.paste(Image.new("RGBA", TALL_SIZE, TORCH + (255,)), (0, 0), glow.filter(ImageFilter.GaussianBlur(220)).point(lambda v: int(v * 0.35)))
    d = ImageDraw.Draw(c)

    bw = rf_badge(Image.new("RGBA", (W, 200)), 0, 0, 76)
    rf_badge(c, int(W / 2 - bw / 2), 110, 76)
    d = ImageDraw.Draw(c)
    # LIVE pill with dot
    lf = font(34)
    lt = spec.get("live_label", "LIVE")
    lw = d.textlength(lt, font=lf) + 100
    y = 236
    d.rounded_rectangle([W / 2 - lw / 2, y, W / 2 + lw / 2, y + 66], radius=33, fill=RED)
    d.ellipse([W / 2 - lw / 2 + 28, y + 23, W / 2 - lw / 2 + 48, y + 43], fill=WHITE)
    d.text((W / 2 - lw / 2 + 64, y + 13), lt, font=lf, fill=WHITE)
    # big question
    qf = font(120)
    words = spec["question"].split()
    lines, cur = [], ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if d.textlength(t, font=qf) <= W - 120 or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    lines.append(cur)
    y = 350
    for i, ln in enumerate(lines):
        col = GOLD if i == len(lines) - 1 else WHITE
        d.text((W / 2 - d.textlength(ln, font=qf) / 2, y), ln, font=qf, fill=col, stroke_width=4, stroke_fill=BG)
        y += 128
    # players: 3 + 2
    players = spec["players"]
    rows = [players[:3], players[3:]]
    size, gap = 230, 48
    y += 40
    for row in rows:
        x = (W - (len(row) * size + (len(row) - 1) * gap)) // 2
        for p in row:
            out = p.get("out")
            d.ellipse([x - 7, y - 7, x + size + 7, y + size + 7], fill=(90, 90, 96) if out else TORCH)
            c.alpha_composite(_circle(_face(spec, p["key"]), size, grey=out), (x, y))
            d = ImageDraw.Draw(c)
            nf = font(38)
            ny = y + size + (30 if p.get("status") else 14)
            d.text((x + size / 2 - d.textlength(p["name"], font=nf) / 2, ny), p["name"], font=nf,
                   fill=(170, 170, 176) if out else WHITE)
            if p.get("status"):
                sf = font(26)
                sw = d.textlength(p["status"], font=sf) + 30
                sx, sy = x + size / 2 - sw / 2, y + size - 30
                d.rounded_rectangle([sx, sy, sx + sw, sy + 44], radius=22, fill=RED if out else GOLD)
                d.text((sx + 15, sy + 7), p["status"], font=sf, fill=WHITE if out else BG)
            x += size + gap
        y += size + 84
    # updates
    y += 6
    for u in spec.get("updates", []):
        uf = font(36, False)
        d.ellipse([90, y + 14, 108, y + 32], fill=TORCH)
        d.text((128, y), u, font=uf, fill=WHITE)
        y += 58
    y += 26
    cf = font(52)
    d.text((W / 2 - d.textlength(spec["cta"], font=cf) / 2, y), spec["cta"], font=cf, fill=WHITE)
    sub = spec.get("cta_sub", "Tap the link below") + "  ↓"
    sf2 = font(36, False)
    d.text((W / 2 - d.textlength(sub, font=sf2) / 2, y + 68), sub, font=sf2, fill=GOLD)
    if y + 110 > H - 360:
        print(f"warning: text runs into the sticker zone (ends at {y + 110})")
    c.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "live-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_story(spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec.get("caption", "") + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
