"""Renders the feed post, the story and the reel layers with Pillow."""
import io
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import config
from .copywriter import Plan
from .feed import Article, site_get

POST_SIZE = (1080, 1350)   # 4:5 feed portrait
TALL_SIZE = (1080, 1920)   # 9:16 story / reel
MARGIN = 72
RIGHT_SAFE = 150           # reel UI buttons sit on the right
BOTTOM_SAFE = 330          # reel caption/UI sits at the bottom

_BOLD = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "/usr/share/fonts/truetype/inter/Inter-ExtraBold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]
_REG = ["/usr/share/fonts/opentype/inter/Inter-Medium.otf", "/usr/share/fonts/truetype/inter/Inter-Medium.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"]


def _font_path(preferred, candidates):
    for p in [preferred, *candidates]:
        if p and os.path.exists(p):
            return p
    return None


BOLD, REG = _font_path(config.FONT_BOLD, _BOLD), _font_path(config.FONT_REGULAR, _REG)


def font(size, bold=True):
    path = BOLD if bold else REG
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


PRIMARY, DARK, LIGHT = hex2rgb(config.BRAND_PRIMARY), hex2rgb(config.BRAND_DARK), hex2rgb(config.BRAND_LIGHT)
PRIMARY_LIGHT = tuple(min(255, int(c + (255 - c) * 0.45)) for c in PRIMARY)  # readable red on dark


# ---------------------------------------------------------------- helpers
_cache: dict[str, Image.Image] = {}


def load_image(url: str | None) -> Image.Image:
    if url in _cache:
        return _cache[url]
    img = None
    if url:
        try:
            if not url.startswith(("http://", "https://")):  # local file (e.g. assets/people/…)
                img = ImageOps.exif_transpose(Image.open(url)).convert("RGB")
            else:
                r = site_get(url, waits=(10, 30))
                img = ImageOps.exif_transpose(Image.open(io.BytesIO(r.content))).convert("RGB")
        except Exception as e:
            print(f"  ! could not load image {url}: {e}")
    if img is None:  # branded fallback: vertical gradient
        img = Image.new("RGB", (1200, 1200), DARK)
        d = ImageDraw.Draw(img)
        for y in range(1200):
            k = y / 1200 * .6
            d.line([(0, y), (1200, y)], fill=tuple(int(DARK[i] * (1 - k) + PRIMARY[i] * k) for i in range(3)))
    _cache[url] = img
    return img


def article_image(a: Article, idx: int) -> Image.Image:
    urls = [u for u, _ in a.images] or [a.image_url]
    return load_image(urls[min(idx, len(urls) - 1)])


def cover(img, size, center_y=0.35):
    return ImageOps.fit(img, size, Image.LANCZOS, centering=(0.5, center_y))


def wrap(draw, text, fnt, max_w):
    lines, cur = [], ""
    for w in text.split():
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def fit_text(draw, text, max_w, max_h, start=110, min_size=40, bold=True, spacing=1.14):
    size = start
    while size >= min_size:
        f = font(size, bold)
        lines = wrap(draw, text, f, max_w)
        if len(lines) * size * spacing <= max_h:
            return f, lines, size
        size -= 4
    f = font(min_size, bold)
    return f, wrap(draw, text, f, max_w), min_size


def draw_lines(draw, xy, lines, fnt, size, fill, spacing=1.14, shadow=False):
    x, y = xy
    for ln in lines:
        if shadow:
            draw.text((x + 2, y + 3), ln, font=fnt, fill=(0, 0, 0, 110))
        draw.text((x, y), ln, font=fnt, fill=fill)
        y += size * spacing
    return y


def text_height(lines, size, spacing=1.14):
    return len(lines) * size * spacing


def pill(draw, xy, text, fnt, bg, fg, pad=(24, 12)):
    x, y = xy
    bbox = fnt.getbbox("AgÄ")
    th = bbox[3] - bbox[1]
    w, h = draw.textlength(text, font=fnt) + pad[0] * 2, th + pad[1] * 2
    draw.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1] - bbox[1]), text, font=fnt, fill=fg)
    return w, h


def pill_size(text, fnt, pad=(24, 12)):
    bbox = fnt.getbbox("AgÄ")
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    return d.textlength(text, font=fnt) + pad[0] * 2, bbox[3] - bbox[1] + pad[1] * 2


def gradient(size, top_alpha=0, bottom_alpha=235, start=0.35, top_fade=0):
    w, h = size
    g = Image.new("L", (1, h))
    for y in range(h):
        k = max(0.0, (y / h - start) / (1 - start))
        a = top_alpha + (bottom_alpha - top_alpha) * min(1, k ** 1.15)
        if top_fade and y < h * 0.18:  # darken the top a little so the brand mark reads
            a = max(a, top_fade * (1 - y / (h * 0.18)))
        g.putpixel((0, y), int(a))
    shade = Image.new("RGBA", size, DARK + (0,))
    shade.putalpha(g.resize(size))
    return shade


def brand_mark(canvas, xy, size=38):
    d = ImageDraw.Draw(canvas)
    if config.LOGO_PATH and os.path.exists(config.LOGO_PATH):
        logo = Image.open(config.LOGO_PATH).convert("RGBA")
        h = int(size * 1.6)
        logo = logo.resize((int(logo.width * h / logo.height), h), Image.LANCZOS)
        canvas.alpha_composite(logo, xy)
        return
    x, y = xy
    d.rectangle([x, y + 4, x + 9, y + size + 4], fill=PRIMARY)
    d.text((x + 22, y), config.BRAND_NAME.upper(), font=font(size), fill=LIGHT)


def progress(canvas, n, active, y=96):
    """Story-style progress segments across the top."""
    d = ImageDraw.Draw(canvas)
    gap, w = 10, TALL_SIZE[0] - 2 * MARGIN
    seg = (w - gap * (n - 1)) / n
    for i in range(n):
        x0 = MARGIN + i * (seg + gap)
        d.rounded_rectangle([x0, y, x0 + seg, y + 7], radius=4,
                            fill=LIGHT + (240,) if i <= active else LIGHT + (80,))


# ---------------------------------------------------------------- feed post
def plan_photo(a: Article, p: Plan) -> Image.Image:
    """The cover photo, cropped by the plan's image_crop when set."""
    src = article_image(a, p.hook_image)
    if getattr(p, "image_crop", None):
        l, t, r, b = p.image_crop
        src = src.crop((int(l * src.width), int(t * src.height), int(r * src.width), int(b * src.height)))
    return src


def render_list_poster(a: Article, p: Plan, path: str):
    """Save-worthy poster: headline over a faded photo, then one row per slide (label + detail)."""
    W, H = POST_SIZE
    band_h = 0
    if p.image_crop:  # cropped photo as a header band (e.g. faces from a graphic with baked-in text)
        src = plan_photo(a, p)
        band_h = int(H * 0.34)
        canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
        # fit the whole crop (no heads cut off); blurred, darkened fill behind it
        bg = cover(src, (W, band_h), 0.4).filter(ImageFilter.GaussianBlur(30))
        canvas.paste(bg, (0, 0))
        canvas.alpha_composite(Image.new("RGBA", (W, band_h), DARK + (150,)), (0, 0))
        fg = src.copy()
        fg.thumbnail((W, band_h), Image.LANCZOS)
        canvas.paste(fg, ((W - fg.width) // 2, 0))
        canvas.alpha_composite(gradient((W, band_h), 0, 255, 0.6, top_fade=110), (0, 0))
    else:
        canvas = cover(article_image(a, p.hook_image), POST_SIZE, 0.25).convert("RGBA")
        canvas.alpha_composite(Image.new("RGBA", POST_SIZE, DARK + (120,)))
        canvas.alpha_composite(gradient(POST_SIZE, 60, 250, 0.18, top_fade=0))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)
    footer_h = 100
    rows = [(s.label.upper(), s.text) for s in p.slides][:8]

    # measure rows at a size that fits the lower part of the poster
    def rows_height(lsize, tsize):
        h = 0
        for lab, txt in rows:
            tl = wrap(d, txt, font(tsize, False), W - 2 * MARGIN - 20)
            h += (lsize + 10 if lab else 0) + len(tl) * int(tsize * 1.22) + 26
        return h
    lsize, tsize = 28, 38
    while rows_height(lsize, tsize) > H * (0.38 if band_h else 0.58) and tsize > 24:
        lsize, tsize = lsize - 1, tsize - 2
    rows_h = rows_height(lsize, tsize)

    top = max(130, band_h - 70)
    _, ph = pill(d, (MARGIN, top), p.kicker.upper(), font(32), PRIMARY, LIGHT)
    y = top + ph + 22
    room = H - footer_h - 40 - rows_h - y - 30
    f, lines, size = fit_text(d, p.hook, W - 2 * MARGIN, max(room, 120), start=78, min_size=42)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT, shadow=True) + 30
    # now grow the rows to fill the space the headline left (up to a comfortable reading size)
    avail = H - footer_h - 40 - y
    for ls, ts in ((32, 46), (31, 44), (30, 42), (29, 40)):
        if ts > tsize and rows_height(ls, ts) <= avail:
            lsize, tsize = ls, ts
            break
    rows_h = rows_height(lsize, tsize)
    y = max(y, y + (avail - rows_h) // 2)  # centre the list in the remaining space

    for lab, txt in rows:
        d.rectangle([MARGIN, y + 4, MARGIN + 6, y + 4 + (lsize + 10 if lab else 0) + int(tsize * 1.1)], fill=PRIMARY)
        x = MARGIN + 22
        if lab:
            d.text((x, y), lab, font=font(lsize), fill=PRIMARY_LIGHT)
            y += lsize + 10
        tf = font(tsize, False)
        tl = wrap(d, txt, tf, W - 2 * MARGIN - 20)
        y = draw_lines(d, (x, y), tl, tf, tsize, LIGHT, spacing=1.22) + 26

    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(32), font(32, False)
    d.text((MARGIN, H - footer_h + 33), (p.footer or "SAVE THIS · FULL STORY IN BIO").upper(), font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 33), config.SITE_DISPLAY, font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)
    return path


def render_post(a: Article, p: Plan, path: str):
    if getattr(p, "style", "photo") == "list" and p.slides:
        return render_list_poster(a, p, path)
    W, H = POST_SIZE
    canvas = Image.new("RGBA", POST_SIZE, DARK + (255,))
    photo_h = int(H * 0.60)
    canvas.paste(cover(plan_photo(a, p), (W, photo_h), 0.3), (0, 0))
    canvas.alpha_composite(gradient((W, photo_h), 0, 200, 0.6, top_fade=110), (0, 0))
    brand_mark(canvas, (MARGIN, 54), 34)
    d = ImageDraw.Draw(canvas)

    footer_h = 110
    y = photo_h - 34
    _, ph = pill(d, (MARGIN, y), p.kicker.upper(), font(32), PRIMARY, LIGHT)
    y += ph + 26
    fact = p.slides[0].text if p.slides else ""
    room = H - footer_h - y - 36
    f, lines, size = fit_text(d, p.hook, W - 2 * MARGIN, room * (0.62 if fact else 1), start=80, min_size=44)
    y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT) + 14
    if fact:
        ff, flines, fsize = fit_text(d, fact, W - 2 * MARGIN, H - footer_h - y - 30, start=36, min_size=26, bold=False)
        draw_lines(d, (MARGIN, y), flines, ff, fsize, LIGHT + (215,), spacing=1.3)

    d.rectangle([0, H - footer_h, W, H], fill=PRIMARY)
    fb, fr = font(34), font(34, False)
    ftxt = (p.footer or "FULL STORY · LINK IN BIO").upper()
    room_f = W - 2 * MARGIN - d.textlength(config.SITE_DISPLAY, font=fr) - 36
    while d.textlength(ftxt, font=fb) > room_f and fb.size > 22:  # never run into the site name
        fb = font(fb.size - 1)
    d.text((MARGIN, H - footer_h + 37 + (34 - fb.size) // 2), ftxt, font=fb, fill=LIGHT)
    d.text((W - MARGIN - d.textlength(config.SITE_DISPLAY, font=fr), H - footer_h + 37), config.SITE_DISPLAY, font=fr, fill=LIGHT)
    canvas.convert("RGB").save(path, "JPEG", quality=92)
    return path


# ---------------------------------------------------------------- story
def render_story(a: Article, p: Plan, path: str):
    W, H = TALL_SIZE
    photo = plan_photo(a, p)
    if getattr(p, "image_crop", None) and photo.width > photo.height * 0.8:
        # wide crop (e.g. two faces side by side): show it whole near the top over a blurred fill
        canvas = cover(photo, TALL_SIZE, 0.4).filter(ImageFilter.GaussianBlur(40)).convert("RGBA")
        canvas.alpha_composite(Image.new("RGBA", TALL_SIZE, DARK + (140,)))
        fg = photo.copy()
        fg = fg.resize((W, int(photo.height * W / photo.width)), Image.LANCZOS)
        canvas.paste(fg, (0, 250))
    else:
        canvas = cover(photo, TALL_SIZE, 0.3).convert("RGBA")
    canvas.alpha_composite(gradient(TALL_SIZE, 30, 250, 0.32, top_fade=120))
    brand_mark(canvas, (MARGIN, 130), 40)
    d = ImageDraw.Draw(canvas)

    # bottom-anchored stack: kicker, hook, teaser, CTA
    f, lines, size = fit_text(d, p.hook, W - 2 * MARGIN, 470, start=100, min_size=56)
    tf, tlines, tsize = fit_text(d, p.story_teaser, W - 2 * MARGIN, 130, start=46, min_size=34, bold=False)
    cta_top = H - 470  # space below is reserved for the link sticker
    y = cta_top - 50 - text_height(tlines, tsize, 1.25) - 30 - text_height(lines, size) - 90
    pill(d, (MARGIN, y), p.kicker.upper(), font(38), PRIMARY, LIGHT)
    y = draw_lines(d, (MARGIN, y + 90), lines, f, size, LIGHT, shadow=True) + 30
    draw_lines(d, (MARGIN, y), tlines, tf, tsize, LIGHT + (225,), spacing=1.25)

    # Leave the bottom clear for Instagram's link sticker (placed by hand when posting)
    d.text((MARGIN, cta_top), "Read the full story", font=font(46), fill=LIGHT)
    d.text((MARGIN, cta_top + 62), "Tap the link below  ↓", font=font(38, False), fill=LIGHT + (215,))
    canvas.convert("RGB").save(path, "JPEG", quality=92)
    return path


# ---------------------------------------------------------------- reel layers
def _slide_bg(a, idx, n, active, blur=False):
    bg = cover(article_image(a, idx), TALL_SIZE, 0.3)
    if blur:
        bg = bg.filter(ImageFilter.GaussianBlur(30))
    bg = bg.convert("RGBA")
    bg.alpha_composite(gradient(TALL_SIZE, 40 if not blur else 150, 245, 0.30, top_fade=130))
    if n:
        progress(bg, n, active)
    brand_mark(bg, (MARGIN, 140), 36)
    return bg


def _text_layer(build):
    layer = Image.new("RGBA", TALL_SIZE, (0, 0, 0, 0))
    build(ImageDraw.Draw(layer), layer)
    return layer


def render_reel_layers(a: Article, p: Plan, out_dir: str) -> list[dict]:
    W, H = TALL_SIZE
    text_w = W - MARGIN - RIGHT_SAFE
    bottom = H - BOTTOM_SAFE
    n = len(p.slides)
    layers = []

    # 1. hook
    def hook(d, _):
        f, lines, size = fit_text(d, p.hook, text_w, 560, start=104, min_size=60)
        _, kh = pill_size(p.kicker.upper(), font(40))
        y = bottom - text_height(lines, size) - kh - 34
        pill(d, (MARGIN, y), p.kicker.upper(), font(40), PRIMARY, LIGHT)
        draw_lines(d, (MARGIN, y + kh + 34), lines, f, size, LIGHT, shadow=True)
    layers.append({"bg": _slide_bg(a, p.hook_image, n, -1), "fg": _text_layer(hook), "dur": 3.2})

    # 2. facts
    for i, s in enumerate(p.slides):
        def fact(d, _, s=s, i=i):
            f, lines, size = fit_text(d, s.text, text_w, 600, start=78, min_size=46)
            lab = s.label.upper()[:36]
            lh = pill_size(lab, font(36))[1] + 30 if lab else 0
            y = bottom - text_height(lines, size) - lh
            if not s.label.startswith("#"):  # ranked labels (#5, #4…) carry their own number
                d.text((MARGIN, y - 92), f"{i + 1:02d}", font=font(64), fill=PRIMARY)
            if lab:
                pill(d, (MARGIN, y), lab, font(36), LIGHT, DARK)
            draw_lines(d, (MARGIN, y + lh), lines, f, size, LIGHT, shadow=True)
        dur = min(5.5, max(3.4, 2.4 + len(s.text) * 0.03))
        layers.append({"bg": _slide_bg(a, s.image, n, i), "fg": _text_layer(fact), "dur": dur})

    # 3. call to action
    def cta(d, _):
        f, lines, size = fit_text(d, "Get the full story", text_w, 300, start=118, min_size=70)
        y = int(H * 0.40)
        y = draw_lines(d, (MARGIN, y), lines, f, size, LIGHT)
        pill(d, (MARGIN, y + 40), f"{config.SITE_DISPLAY}  ↗", font(56), PRIMARY, LIGHT, pad=(42, 28))
        d.text((MARGIN, y + 210), "Link in bio · Follow for more", font=font(40, False), fill=LIGHT)
    layers.append({"bg": _slide_bg(a, p.hook_image, 0, 0, blur=True), "fg": _text_layer(cta), "dur": 3.0})

    for i, L in enumerate(layers):
        L["bg_path"] = os.path.join(out_dir, f"reel_{i}_bg.png")
        L["fg_path"] = os.path.join(out_dir, f"reel_{i}_fg.png")
        L["bg"].convert("RGB").save(L["bg_path"])
        L["fg"].save(L["fg_path"])
    return [{"bg": L["bg_path"], "fg": L["fg_path"], "dur": L["dur"]} for L in layers]


def preview(layers: list[dict], path: str):
    """Still preview of each reel slide (for review artifacts)."""
    frames = []
    for L in layers:
        f = Image.open(L["bg"]).convert("RGBA")
        f.alpha_composite(Image.open(L["fg"]))
        frames.append(f.convert("RGB").resize((360, 640)))
    sheet = Image.new("RGB", (len(frames) * 370 - 10, 640), "white")
    for i, f in enumerate(frames):
        sheet.paste(f, (i * 370, 0))
    sheet.save(path, quality=85)
