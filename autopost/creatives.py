"""Renders the feed post, the story and the reel slides with Pillow."""
import io
import os

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import config
from .copywriter import Copy
from .feed import UA, Article

POST_SIZE = (1080, 1350)   # 4:5 feed portrait
TALL_SIZE = (1080, 1920)   # 9:16 story / reel
MARGIN = 72

_BOLD_CANDIDATES = [
    "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
    "/usr/share/fonts/truetype/inter/Inter-ExtraBold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
_REG_CANDIDATES = [
    "/usr/share/fonts/opentype/inter/Inter-Medium.otf",
    "/usr/share/fonts/truetype/inter/Inter-Medium.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]


def _font_path(preferred, candidates):
    for p in [preferred, *candidates]:
        if p and os.path.exists(p):
            return p
    return None


BOLD = _font_path(config.FONT_BOLD, _BOLD_CANDIDATES)
REG = _font_path(config.FONT_REGULAR, _REG_CANDIDATES)


def font(size, bold=True):
    path = BOLD if bold else REG
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


PRIMARY, DARK, LIGHT = hex2rgb(config.BRAND_PRIMARY), hex2rgb(config.BRAND_DARK), hex2rgb(config.BRAND_LIGHT)


# ---------------------------------------------------------------- helpers
def load_image(url: str | None) -> Image.Image:
    if url:
        try:
            r = requests.get(url, headers=UA, timeout=30)
            r.raise_for_status()
            return ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB")
        except Exception as e:
            print(f"  ! could not load image {url}: {e}")
    # branded fallback: diagonal gradient
    w, h = 1200, 1200
    img = Image.new("RGB", (w, h), DARK)
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(DARK[i] * (1 - k * .6) + PRIMARY[i] * k * .6) for i in range(3)))
    return img


def cover(img, size):
    return ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, 0.4))


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, max_w, max_h, start=110, min_size=40, bold=True, spacing=1.12):
    """Largest font size at which `text` wraps into the box."""
    size = start
    while size >= min_size:
        f = font(size, bold)
        lines = wrap(draw, text, f, max_w)
        if len(lines) * size * spacing <= max_h:
            return f, lines, size
        size -= 4
    f = font(min_size, bold)
    return f, wrap(draw, text, f, max_w), min_size


def draw_lines(draw, xy, lines, fnt, size, fill, spacing=1.12, align="left", width=None):
    x, y = xy
    for ln in lines:
        lx = x
        if align == "center" and width:
            lx = x + (width - draw.textlength(ln, font=fnt)) / 2
        draw.text((lx, y), ln, font=fnt, fill=fill)
        y += size * spacing
    return y


def pill(draw, xy, text, fnt, bg, fg, pad=(26, 14), radius=None):
    x, y = xy
    tw = draw.textlength(text, font=fnt)
    bbox = fnt.getbbox("Ag")
    th = bbox[3] - bbox[1]
    w, h = tw + pad[0] * 2, th + pad[1] * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=radius or h // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1] - bbox[1]), text, font=fnt, fill=fg)
    return w, h


def gradient(size, top_alpha=0, bottom_alpha=235, start=0.35):
    w, h = size
    g = Image.new("L", (1, h))
    for y in range(h):
        k = max(0.0, (y / h - start) / (1 - start))
        g.putpixel((0, y), int(top_alpha + (bottom_alpha - top_alpha) * min(1, k ** 1.2)))
    g = g.resize(size)
    shade = Image.new("RGBA", size, DARK + (0,))
    shade.putalpha(g)
    return shade


def paste_logo(canvas, xy, height=70):
    if config.LOGO_PATH and os.path.exists(config.LOGO_PATH):
        logo = Image.open(config.LOGO_PATH).convert("RGBA")
        logo = logo.resize((int(logo.width * height / logo.height), height), Image.LANCZOS)
        canvas.alpha_composite(logo, xy)
        return True
    return False


def brand_mark(canvas, draw, xy, size=40):
    if not paste_logo(canvas, xy, height=int(size * 1.6)):
        x, y = xy
        draw.rectangle([x, y + 4, x + 10, y + size + 4], fill=PRIMARY)
        draw.text((x + 22, y), config.BRAND_NAME.upper(), font=font(size), fill=LIGHT)


# ---------------------------------------------------------------- formats
def render_post(src: Image.Image, c: Copy, path: str):
    W, H = POST_SIZE
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    photo_h = int(H * 0.58)
    canvas.paste(cover(src, (W, photo_h)), (0, 0))
    canvas.alpha_composite(gradient((W, photo_h), 0, 180, 0.55), (0, 0))
    d = ImageDraw.Draw(canvas)
    brand_mark(canvas, d, (MARGIN, 56), 36)

    y = photo_h - 40
    _, ph = pill(d, (MARGIN, y), c.kicker.upper(), font(34), PRIMARY, LIGHT)
    y += ph + 34
    footer_h = 120
    f, lines, size = fit_text(d, c.hook, W - 2 * MARGIN, H - footer_h - y - 30, start=84, min_size=44)
    draw_lines(d, (MARGIN, y), lines, f, size, LIGHT)

    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb = font(36)
    d.text((MARGIN, H - footer_h + 40), "FULL STORY · LINK IN BIO", font=fb, fill=LIGHT)
    site = config.SITE_DISPLAY
    d.text((W - MARGIN - d.textlength(site, font=font(36, False)), H - footer_h + 40), site,
           font=font(36, False), fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)
    return path


def render_story(src: Image.Image, c: Copy, path: str):
    W, H = TALL_SIZE
    canvas = cover(src, TALL_SIZE).convert("RGBA")
    canvas.alpha_composite(gradient(TALL_SIZE, 60, 250, 0.30))
    d = ImageDraw.Draw(canvas)
    brand_mark(canvas, d, (MARGIN, 120), 40)

    # Headline block, lower-middle third
    y = int(H * 0.50)
    _, ph = pill(d, (MARGIN, y), c.kicker.upper(), font(38), PRIMARY, LIGHT)
    y += ph + 36
    f, lines, size = fit_text(d, c.hook, W - 2 * MARGIN, 420, start=104, min_size=56)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT)

    # CTA block (Instagram's API cannot add link stickers, so the CTA is drawn in)
    cta_y = H - 330
    d.text((MARGIN, cta_y), "Read the full story", font=font(44, False), fill=LIGHT)
    fb = font(54)
    label = f"{config.SITE_DISPLAY}  ↗"
    pill(d, (MARGIN, cta_y + 76), label, fb, LIGHT, DARK, pad=(40, 26))
    d.text((MARGIN, cta_y + 210), "Link in bio", font=font(36, False), fill=LIGHT + (210,))
    canvas.convert("RGB").save(path, "JPEG", quality=92)
    return path


def render_reel_slides(src: Image.Image, c: Copy, out_dir: str) -> list[str]:
    W, H = TALL_SIZE
    slides = []

    # 1. Hook
    s = cover(src, TALL_SIZE).convert("RGBA")
    s.alpha_composite(gradient(TALL_SIZE, 40, 245, 0.35))
    d = ImageDraw.Draw(s)
    brand_mark(s, d, (MARGIN, 150), 40)
    y = int(H * 0.55)
    _, ph = pill(d, (MARGIN, y), c.kicker.upper(), font(40), PRIMARY, LIGHT)
    f, lines, size = fit_text(d, c.hook, W - 2 * MARGIN, 480, start=110, min_size=60)
    draw_lines(d, (MARGIN, y + ph + 40), lines, f, size, LIGHT)
    slides.append(s)

    # 2-4. Key facts over a blurred, darkened version of the photo
    bg = cover(src, TALL_SIZE).filter(ImageFilter.GaussianBlur(28)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", TALL_SIZE, DARK + (185,)))
    for i, beat in enumerate(c.beats[:3], 1):
        s = bg.copy()
        d = ImageDraw.Draw(s)
        brand_mark(s, d, (MARGIN, 150), 40)
        d.text((MARGIN, int(H * 0.30)), f"{i:02d}", font=font(150), fill=PRIMARY)
        d.rectangle([MARGIN, int(H * 0.30) + 190, MARGIN + 120, int(H * 0.30) + 200], fill=LIGHT)
        f, lines, size = fit_text(d, beat, W - 2 * MARGIN, 700, start=88, min_size=50)
        draw_lines(d, (MARGIN, int(H * 0.30) + 250), lines, f, size, LIGHT, spacing=1.2)
        slides.append(s)

    # 5. Call to action
    s = Image.new("RGBA", TALL_SIZE, PRIMARY + (255,))
    d = ImageDraw.Draw(s)
    if not paste_logo(s, (MARGIN, 150), 90):
        d.text((MARGIN, 150), config.BRAND_NAME.upper(), font=font(56), fill=LIGHT)
    f, lines, size = fit_text(d, "Get the full story", W - 2 * MARGIN, 400, start=130, min_size=80)
    y = draw_lines(d, (MARGIN, int(H * 0.36)), lines, f, size, LIGHT)
    pill(d, (MARGIN, y + 50), f"{config.SITE_DISPLAY}  ↗", font(58), LIGHT, PRIMARY, pad=(44, 28))
    d.text((MARGIN, y + 230), "Link in bio · Follow for daily news", font=font(40, False), fill=LIGHT)
    slides.append(s)

    paths = []
    for i, s in enumerate(slides):
        p = os.path.join(out_dir, f"reel_slide_{i}.png")
        s.convert("RGB").save(p)
        paths.append(p)
    return paths


def render_all(a: Article, c: Copy, out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    src = load_image(a.image_url)
    return {
        "post": render_post(src, c, os.path.join(out_dir, "post.jpg")),
        "story": render_story(src, c, os.path.join(out_dir, "story.jpg")),
        "reel_slides": render_reel_slides(src, c, out_dir),
    }
