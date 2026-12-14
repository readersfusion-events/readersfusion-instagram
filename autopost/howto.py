"""'How to' story: type-led, numbered steps, in the site's charcoal + gold article style.

No photo needed. Spec (JSON):
{
  "slug": "bigg-boss-20-how-to-vote",
  "kicker": "BIGG BOSS 20 · HOW TO VOTE",
  "headline": ["SAVE YOUR", "FAVOURITE"],
  "sub": "...",
  "steps": [["Open JioHotstar", "Update the app first"], ...],
  "chips_label": "STILL IN THE HOUSE",
  "chips": [["Amrapali Dubey", false], ["Qazi Touqeer · Finalist", true], ...],
  "warning": "No SMS. No missed call. Anyone selling votes is a scam.",
  "cta": "Full voting guide", "cta_sub": "Tap the link below",
  "caption": "...", "hashtags": [...]
}
Usage: python -m autopost.howto <spec.json> [out_dir]
Writes story.jpg (9:16, bottom kept clear for the link sticker) and caption.txt.
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import TALL_SIZE, font
from .mystery import rf_badge

CHAR = (20, 20, 25)
GOLD = (228, 178, 58)
CREAM = (238, 222, 186)
WHITE = (255, 255, 255)
MUTED = (178, 176, 186)
WINE = (120, 24, 40)


def _bg(size):
    W, H = size
    bg = Image.new("RGBA", size, CHAR + (255,))
    glow = Image.new("L", size, 0)
    ImageDraw.Draw(glow).ellipse([W * 0.35, -H * 0.15, W * 1.5, H * 0.45], fill=255)
    bg.paste(Image.new("RGBA", size, (92, 22, 38, 255)), (0, 0),
             glow.filter(ImageFilter.GaussianBlur(220)).point(lambda v: int(v * 0.55)))
    glow2 = Image.new("L", size, 0)
    ImageDraw.Draw(glow2).ellipse([-W * 0.6, H * 0.55, W * 0.5, H * 1.2], fill=255)
    bg.paste(Image.new("RGBA", size, (60, 18, 30, 255)), (0, 0),
             glow2.filter(ImageFilter.GaussianBlur(220)).point(lambda v: int(v * 0.45)))
    return bg


def _chips(d, x, y, chips, max_w, size=30):
    f = font(size)
    h = int(size * 1.9)
    cx = x
    for text, hi in chips:
        w = d.textlength(text, font=f) + size * 1.3
        if cx + w > x + max_w:
            cx, y = x, y + h + 14
        d.rounded_rectangle([cx, y, cx + w, y + h], radius=h // 2, fill=GOLD if hi else WHITE)
        bb = f.getbbox(text)
        d.text((cx + size * 0.65, y + (h - (bb[3] - bb[1])) / 2 - bb[1]), text, font=f, fill=CHAR)
        cx += w + 14
    return y + h


def _steps(canvas, M, y, spec):
    W = canvas.width
    d = ImageDraw.Draw(canvas)
    # numbered steps on a translucent card
    steps = spec["steps"]
    row = 96
    card_h = row * len(steps) + 36
    card = Image.new("RGBA", TALL_SIZE, (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle([M - 10, y, W - M + 10, y + card_h], 30, fill=(255, 255, 255, 16),
                                           outline=(255, 255, 255, 40), width=2)
    canvas.alpha_composite(card)
    d = ImageDraw.Draw(canvas)
    sy = y + 26
    for i, (title, detail) in enumerate(steps, 1):
        r = 34
        cx, cy = M + 30 + r, sy + 40
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD)
        nf = font(38)
        t = str(i)
        bb = nf.getbbox(t)
        d.text((cx - d.textlength(t, font=nf) / 2, cy - (bb[1] + bb[3]) / 2), t, font=nf, fill=CHAR)
        tx = cx + r + 30
        d.text((tx, sy + 6), title, font=font(40), fill=WHITE)
        d.text((tx, sy + 56), detail, font=font(28, False), fill=MUTED)
        sy += row
    y += card_h + 36
    return y


def _teasers(canvas, M, y, spec):
    """What the guide answers, as a checklist, without the answers."""
    W = canvas.width
    rows = spec["teasers"]
    row = 82
    head = 64 if spec.get("teaser_title") else 0
    card_h = head + row * len(rows) + 40
    card = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle([M - 10, y, W - M + 10, y + card_h], 30, fill=(255, 255, 255, 16),
                                           outline=(255, 255, 255, 40), width=2)
    canvas.alpha_composite(card)
    d = ImageDraw.Draw(canvas)
    sy = y + 30
    if head:
        d.text((M + 26, sy), spec["teaser_title"].upper(), font=font(28), fill=GOLD)
        sy += head
    for text in rows:
        r = 24
        cx, cy = M + 26 + r, sy + 26
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD)
        d.line([(cx - 11, cy + 1), (cx - 3, cy + 9), (cx + 12, cy - 8)], fill=CHAR, width=6)
        d.text((cx + r + 26, sy + 4), text, font=font(38), fill=WHITE)
        sy += row
    return y + card_h + 36


def render_story(spec, path):
    W, H = TALL_SIZE
    M = 64
    canvas = _bg(TALL_SIZE)
    rf_badge(canvas, M, 120, 84)
    d = ImageDraw.Draw(canvas)

    y = 256
    d.text((M, y), spec["kicker"].upper(), font=font(34), fill=CREAM)
    y += 62
    l1, l2 = spec["headline"]
    hs = 118
    hf = font(hs)
    while max(d.textlength(l1, font=hf), d.textlength(l2, font=hf)) > W - 2 * M:
        hs -= 4
        hf = font(hs)
    d.text((M, y), l1, font=hf, fill=WHITE)
    y += int(hs * 1.04)
    d.text((M, y), l2, font=hf, fill=GOLD)
    y += int(hs * 1.18)
    if spec.get("sub"):
        d.text((M, y), spec["sub"], font=font(36, False), fill=CREAM)
        y += 74

    if spec.get("teasers"):
        y = _teasers(canvas, M, y, spec)
        d = ImageDraw.Draw(canvas)
    else:
        y = _steps(canvas, M, y, spec)
        d = ImageDraw.Draw(canvas)

    if spec.get("chips"):
        d.text((M, y), spec["chips_label"].upper(), font=font(26), fill=CREAM)
        y = _chips(d, M, y + 44, spec["chips"], W - 2 * M) + 30

    if spec.get("warning"):
        wf = font(28)
        wh = 70
        d.rounded_rectangle([M - 10, y, W - M + 10, y + wh], 18, fill=WINE)
        d.text((M + 18, y + wh / 2 - 17), "⚠  " + spec["warning"], font=wf, fill=WHITE)
        y += wh + 34

    d.text((M, y), spec.get("cta", "Full guide"), font=font(48), fill=WHITE)
    d.text((M, y + 62), spec.get("cta_sub", "Tap the link below") + "  ↓", font=font(36, False), fill=CREAM)
    if y + 62 + 50 > H - 360:
        print(f"warning: text runs into the sticker zone (ends at {y + 112}, zone starts at {H - 360})")
    canvas.convert("RGB").save(path, "JPEG", quality=94)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "howto-" + spec["slug"])
    os.makedirs(out, exist_ok=True)
    render_story(spec, os.path.join(out, "story.jpg"))
    tags = " ".join("#" + t.lstrip("#") for t in spec.get("hashtags", []))
    with open(os.path.join(out, "caption.txt"), "w") as fh:
        fh.write(spec.get("caption", "") + ("\n.\n" + tags if tags else ""))
    print(out)
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
