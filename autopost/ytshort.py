"""YouTube Short (9:16, under 60 s) from a beat script: Kokoro voiceover, one vertical frame per beat with a
slow push-in, music bed and big burned-in captions (2-4 words at a time, for sound-off viewing).

Spec: like plans/*.video.json, plus "format": "short". Visual types: title, card, stat.
Usage: python -m autopost.ytshort <spec.json> [out_dir]  ->  short.mp4, youtube.txt
Needs kokoro-onnx + model files in $KOKORO_DIR, ffmpeg with libass, the Inter font installed.
"""
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFilter

from .creatives import cover, font
from .mystery import rf_badge
from .ytvideo import FPS, GAP, Imgs, run, tts

W, H = 1080, 1920
BG = (10, 14, 18)
TORCH = (244, 138, 38)
GOLD = (240, 196, 92)
WHITE = (255, 255, 255)
CAP_Y = 1330          # caption block centre; frame content stays above ~1240
FONTS_DIR = "/usr/share/fonts/opentype/inter"


def _blur_bg(img, darken=170):
    bg = cover(img, (W, H), 0.3).filter(ImageFilter.GaussianBlur(30)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), BG + (darken,)))
    return bg


def _round(img, size, radius, focus=0.3):
    im = cover(img, size, focus).convert("RGBA")
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size[0] - 1, size[1] - 1], radius, fill=255)
    im.putalpha(m)
    return im


def _circle(img, d):
    im = cover(img, (d, d), 0.25).convert("RGBA")
    m = Image.new("L", (d, d), 0)
    ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
    im.putalpha(m)
    return im


def _wrap(d, text, f, max_w):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def _centered_block(d, text, y, size, fill, max_w=W - 140, min_size=56, spacing=1.08):
    f = font(size)
    lines = _wrap(d, text, f, max_w)
    while len(lines) > 2 and size > min_size:
        size -= 6
        f = font(size)
        lines = _wrap(d, text, f, max_w)
    for ln in lines:
        d.text((W / 2 - d.textlength(ln, font=f) / 2, y), ln, font=f, fill=fill, stroke_width=3, stroke_fill=BG)
        y += int(size * spacing)
    return y


def _chrome(c, section):
    bw = rf_badge(Image.new("RGBA", (W, 200)), 0, 0, 70)
    rf_badge(c, W - 50 - bw, 90, 70)
    if section:
        d = ImageDraw.Draw(c)
        f = font(28)
        w = d.textlength(section, font=f) + 44
        d.rounded_rectangle([50, 100, 50 + w, 150], radius=25, fill=TORCH)
        d.text((72, 110), section, font=f, fill=BG)


def _faces(c, I, people, names, y, size):
    d = ImageDraw.Draw(c)
    rows = [people[:3], people[3:]] if len(people) > 3 else [people]
    for row in rows:
        gap = 34
        x = (W - (len(row) * size + (len(row) - 1) * gap)) // 2
        for p in row:
            d.ellipse([x - 7, y - 7, x + size + 7, y + size + 7], fill=TORCH)
            c.alpha_composite(_circle(I.face(p), size), (x, y))
            n = names.get(p, p.title())
            nf = font(34)
            d.text((x + size / 2 - d.textlength(n, font=nf) / 2, y + size + 14), n, font=nf, fill=WHITE)
            x += size + gap
        y += size + 90
    return y


def frame(spec, I, beat):
    v = beat["visual"]
    names = spec.get("people", {})
    t = v["type"]
    if t == "title":
        c = _blur_bg(I.get("group"), 185)
        d = ImageDraw.Draw(c)
        y = _centered_block(d, v["headline"], 250, 118, WHITE)
        if v.get("sub"):
            y = _centered_block(d, v["sub"], y + 10, 46, GOLD, min_size=36)
        _faces(c, I, v["faces"], names, max(y + 50, 540), (210 if v.get("sub") else 250) if len(v["faces"]) > 3 else 300)
    elif t == "card":
        c = _blur_bg(I.face(v["person"]))
        d = ImageDraw.Draw(c)
        pw, ph = 760, 760
        x0, y0 = (W - pw) // 2, 220
        d.rounded_rectangle([x0 - 12, y0 - 12, x0 + pw + 12, y0 + ph + 12], 48, fill=TORCH)
        c.alpha_composite(_round(I.face(v["person"]), (pw, ph), 38), (x0, y0))
        d = ImageDraw.Draw(c)
        kf = font(40)
        kw = d.textlength(v["kicker"], font=kf) + 56
        d.rounded_rectangle([W / 2 - kw / 2, y0 + ph - 30, W / 2 + kw / 2, y0 + ph + 42], radius=36, fill=BG)
        d.text((W / 2 - kw / 2 + 28, y0 + ph - 18), v["kicker"], font=kf, fill=TORCH)
        _centered_block(d, v["big"], y0 + ph + 70, 96, WHITE, min_size=60)
    elif t == "stat":
        c = _blur_bg(I.face(v["faces"][0]) if v.get("faces") else I.get("group"), 190)
        d = ImageDraw.Draw(c)
        kf = font(44)
        d.text((W / 2 - d.textlength(v["kicker"], font=kf) / 2, 280), v["kicker"], font=kf, fill=TORCH)
        y = _centered_block(d, v["big"], 350, 140, WHITE, min_size=80)
        y = _centered_block(d, v.get("label", ""), y + 20, 46, GOLD, min_size=34)
        if v.get("faces"):
            _faces(c, I, v["faces"], names, y + 60, 300 if len(v["faces"]) <= 2 else 230)
    else:
        raise ValueError(t)
    # keep the caption band readable
    band = Image.new("L", (W, H), 0)
    ImageDraw.Draw(band).rectangle([0, CAP_Y - 160, W, CAP_Y + 160], fill=255)
    c.paste(Image.new("RGBA", (W, H), BG + (255,)), (0, 0), band.filter(ImageFilter.GaussianBlur(60)).point(lambda x: int(x * 0.55)))
    _chrome(c, beat.get("section"))
    return c.convert("RGB")


# ---------------------------------------------------------------- captions
def _chunks(text, max_words=4):
    words = text.replace("—", " ").split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.,?!:;]$", w) and len(cur) >= 2:
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def _ass_time(s):
    h, m = int(s // 3600), int(s % 3600 // 60)
    return f"{h}:{m:02d}:{s % 60:05.2f}"


def write_ass(beats, durs, path):
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter ExtraBold,84,&H00FFFFFF,&H00FFFFFF,&H00120E0A,&H64000000,0,0,0,0,100,100,0,0,1,7,3,5,70,70,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    t = 0.0
    for b, dur in zip(beats, durs):
        speech = dur - GAP
        chunks = _chunks(b["text"])
        weights = [len(c) + (6 if re.search(r"[.,?!]$", c) else 0) for c in chunks]
        total = sum(weights)
        ct = t
        for c, w in zip(chunks, weights):
            d = speech * w / total
            txt = c.upper().replace("{", "(").replace("}", ")")
            # highlight numbers and money in torch orange
            txt = re.sub(r"(\$?\d[\d,.%$-]*)", r"{\\c&H2689F4&}\1{\\c&HFFFFFF&}", txt)
            ev.append(f"Dialogue: 0,{_ass_time(ct)},{_ass_time(ct + d)},Cap,,0,0,0,,{{\\pos({W // 2},{CAP_Y})}}{txt}")
            ct += d
        t += dur
    open(path, "w").write(head + "\n".join(ev) + "\n")


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "short-" + spec["slug"])
    work = os.path.join(out, "work")
    os.makedirs(work, exist_ok=True)
    beats = spec["beats"]
    I = Imgs(spec)
    print("voiceover…")
    durs = tts(spec, beats, work)
    print("frames + clips…")
    clips = []
    for i, (b, dur) in enumerate(zip(beats, durs)):
        png = os.path.join(work, f"f_{i:02d}.png")
        frame(spec, I, b).save(png)
        clip = os.path.join(work, f"c_{i:02d}.mp4")
        n = int(round(dur * FPS))
        run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-vf",
             f"scale={W*2}:{H*2},zoompan=z='1+0.07*on/{max(n, 1)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},format=yuv420p",
             "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", clip])
        clips.append(clip)
    print("assemble…")
    lst = os.path.join(work, "clips.txt")
    open(lst, "w").writelines(f"file '{os.path.abspath(c)}'\n" for c in clips)
    alst = os.path.join(work, "vo.txt")
    open(alst, "w").writelines(f"file '{os.path.abspath(os.path.join(work, f'vo_{i:02d}.wav'))}'\n" for i in range(len(beats)))
    vo = os.path.join(work, "vo.wav")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alst, "-c", "copy", vo])
    ass = os.path.join(work, "captions.ass")
    write_ass(beats, durs, ass)
    total = sum(durs)
    short = os.path.join(out, "short.mp4")
    music = spec.get("music")
    afilter = (f"[2:a]volume=0.10,afade=t=in:d=1,afade=t=out:st={max(0, total - 2):.2f}:d=2[m];"
               f"[1:a][m]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5[a]")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", vo, "-stream_loop", "-1", "-i", music,
         "-filter_complex", f"[0:v]ass={os.path.abspath(ass)}:fontsdir={FONTS_DIR}[v];" + afilter,
         "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-c:a", "aac",
         "-b:a", "192k", "-t", f"{total:.2f}", "-movflags", "+faststart", short])
    yt = spec.get("youtube", {})
    open(os.path.join(out, "youtube.txt"), "w").write(
        "TITLE\n" + yt.get("title", "") + "\n\nDESCRIPTION\n" + yt.get("description", "").strip() +
        "\n\nTAGS\n" + ", ".join(yt.get("tags", [])) + "\n")
    print(out, f"{total:.1f}s")
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
