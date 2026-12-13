"""'Mystery entry' creatives: a lit silhouette with a question mark, for a reveal nobody knows yet.

No article or photo needed. Spec (JSON):
{
  "slug": "roadies-rebirth-wild-card",
  "kicker": "ROADIES REBIRTH", "badge": "WILD CARD ENTRY",
  "hook": "...", "sub": "...", "fields": [["Name", "???"], ["Gang", "???"]],
  "footer": "FOLLOW TO SEE THE REVEAL", "story_hook": "...", "story_cta": "...",
  "caption": "...", "hashtags": ["..."]
}
Usage: python -m autopost.mystery <spec.json> [out_dir]
Writes post.jpg (4:5), story.jpg (9:16, bottom left clear for a sticker) and caption.txt.
"""
import json
import os
import random
import sys

from PIL import Image, ImageDraw, ImageFilter

from . import config
from .creatives import (DARK, LIGHT, MARGIN, POST_SIZE, PRIMARY, TALL_SIZE, brand_mark, draw_lines, fit_text, font,
                        pill)


def _silhouette_mask(w, h):
    """Head-and-shoulders shape, w x h, smoothed so it reads as a person, not a keyhole."""
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    hw, hh = int(w * 0.34), int(h * 0.40)
    hx = (w - hw) // 2
    d.ellipse([hx, int(h * 0.03), hx + hw, int(h * 0.03) + hh], fill=255)            # head
    d.polygon([(w * 0.40, h * 0.36), (w * 0.60, h * 0.36), (w * 0.63, h * 0.55), (w * 0.37, h * 0.55)],
              fill=255)                                                                 # neck
    d.ellipse([w * 0.02, h * 0.56, w * 0.98, h * 1.5], fill=255)                         # shoulders
    d.ellipse([w * 0.22, h * 0.48, w * 0.78, h * 0.80], fill=255)                        # trapezius
    m = m.filter(ImageFilter.GaussianBlur(int(w * 0.04))).point(lambda v: 255 if v > 128 else 0)
    return m.filter(ImageFilter.GaussianBlur(1.2))


def _scene(size, fig_box):
    W, H = size
    bg = Image.new("RGBA", size, DARK + (255,))
    # spotlight cone from the top
    light = Image.new("L", size, 0)
    ld = ImageDraw.Draw(light)
    cx = (fig_box[0] + fig_box[2]) // 2
    ld.polygon([(cx - 90, -10), (cx + 90, -10), (cx + W * 0.55, H), (cx - W * 0.55, H)], fill=70)
    light = light.filter(ImageFilter.GaussianBlur(60))
    bg.paste(Image.new("RGBA", size, PRIMARY + (255,)), (0, 0), light)
    # red glow behind the figure
    glow = Image.new("L", size, 0)
    gd = ImageDraw.Draw(glow)
    fx0, fy0, fx1, fy1 = fig_box
    gd.ellipse([fx0 - 40, fy0 - 40, fx1 + 40, fy0 + (fy1 - fy0) * 0.75], fill=190)
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    bg.paste(Image.new("RGBA", size, PRIMARY + (255,)), (0, 0), glow)
    # film grain / static
    rnd = random.Random(7)
    noise = Image.new("L", size, 0)
    nd = ImageDraw.Draw(noise)
    for _ in range(W * H // 90):
        nd.point((rnd.randrange(W), rnd.randrange(H)), fill=rnd.randrange(40, 120))
    bg.paste(Image.new("RGBA", size, LIGHT + (255,)), (0, 0), noise.point(lambda v: v // 3))
    # silhouette with a thin red rim light
    fw, fh = fx1 - fx0, fy1 - fy0
    mask = _silhouette_mask(fw, fh)
    rim = mask.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(6))
    bg.paste(Image.new("RGBA", (fw, fh), (255, 90, 110, 255)), (fx0, fy0), rim)
    bg.paste(Image.new("RGBA", (fw, fh), (8, 8, 12, 255)), (fx0, fy0), mask)
    # big question mark on the face
    d = ImageDraw.Draw(bg)
    qf = font(int(fh * 0.34))
    q = "?"
    qw = d.textlength(q, font=qf)
    qb = qf.getbbox(q)
    hy = fy0 + int(fh * 0.02) + int(fh * 0.42) // 2
    d.text((fx0 + fw / 2 - qw / 2, hy - (qb[1] + qb[3]) / 2), q, font=qf, fill=PRIMARY)
    # fade the bottom of the figure into the page
    fade = Image.new("L", (1, H))
    for y in range(H):
        fade.putpixel((0, y), int(255 * max(0, min(1, (y - fy1 + fh * 0.30) / (fh * 0.30))) ** 1.5))
        over = Image.new("RGBA", size, DARK + (0,))
    over.putalpha(fade.resize(size))
    bg.alpha_composite(over)
    return bg


def _fields(d, x, y, fields, W, fsize=30):
    """'Name ???' style dossier rows."""
    lf, vf = font(fsize, False), font(fsize)
    for label, value in fields:
        d.text((x, y), label.upper(), font=lf, fill=LIGHT + (170,))
        d.text((x + int(fsize * 5.5), y), value, font=vf, fill=LIGHT)
        y += int(fsize * 1.65)
    return y


def render_post(spec, path):
    W, H = POST_SIZE
    fig = (W // 2 - 310, 160, W // 2 + 310, 830)
    canvas = _scene(POST_SIZE, fig)
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)
    bw, _ = pill(d, (MARGIN, 118), spec["badge"].upper(), font(30), PRIMARY, LIGHT, pad=(22, 10))
    footer_h = 100
    y = 760
    d.text((MARGIN, y), spec["kicker"].upper(), font=font(30), fill=(255, 150, 165))
    y += 46
    f, lines, size = fit_text(d, spec["hook"], W - 2 * MARGIN, 250, start=92, min_size=56)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT, shadow=True) + 14
    if spec.get("sub"):
        sf, sl, ss = fit_text(d, spec["sub"], W - 2 * MARGIN, H - footer_h - y - 30, start=36, min_size=26, bold=False)
        draw_lines(d, (MARGIN, y), sl, sf, ss, LIGHT + (215,), spacing=1.25)
    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(34), font(30, False)
    d.text((MARGIN, H - footer_h + 30), spec["footer"].upper(), font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 33), config.SITE_DISPLAY,
           font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def render_story(spec, path):
    W, H = TALL_SIZE
    fig = (W // 2 - 320, 290, W // 2 + 320, 960)
    canvas = _scene(TALL_SIZE, fig)
    brand_mark(canvas, (MARGIN, 110), 40)
    d = ImageDraw.Draw(canvas)
    pill(d, (MARGIN, 190), spec["badge"].upper(), font(36), PRIMARY, LIGHT, pad=(26, 12))
    y = 900
    d.text((MARGIN, y), spec["kicker"].upper(), font=font(34), fill=(255, 150, 165))
    y += 54
    f, lines, size = fit_text(d, spec.get("story_hook", spec["hook"]), W - 2 * MARGIN, 260, start=96, min_size=60)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT, shadow=True) + 26
    if spec.get("fields"):
        # dossier card
        rows = spec["fields"]
        ch = 40 + len(rows) * 60
        card = Image.new("RGBA", TALL_SIZE, (0, 0, 0, 0))
        ImageDraw.Draw(card).rounded_rectangle([MARGIN, y, W - MARGIN, y + ch], 24, fill=(255, 255, 255, 20),
                                               outline=PRIMARY + (255,), width=3)
        canvas.alpha_composite(card)
        d = ImageDraw.Draw(canvas)
        _fields(d, MARGIN + 36, y + 26, rows, W, 36)
        y += ch + 20
    sticker_zone = 380
    cta_y = H - sticker_zone - 110
    d.text((MARGIN, cta_y), spec.get("story_cta", "Follow for the reveal"), font=font(52), fill=LIGHT)
    d.text((MARGIN, cta_y + 66), spec.get("story_cta_sub", "Drop your guess below  ↓"), font=font(38, False),
           fill=LIGHT + (215,))
    canvas.convert("RGB").save(path, "JPEG", quality=92)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "mystery-" + spec["slug"])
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
