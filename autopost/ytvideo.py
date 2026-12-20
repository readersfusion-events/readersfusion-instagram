"""YouTube explainer video (16:9) from a beat script: free neural voiceover (Kokoro, offline), one designed frame
per beat with a slow push-in, music bed, burned-in-free captions (.srt), chapters and a thumbnail.

Spec: see plans/*.video.json. Each beat = {"text": narration (captions), "say": optional respelling for the voice, "visual": {...}, "section": "...", "chapter": "..."}.
Visual types: title, photo, card, stat, list, duo.

Usage: python -m autopost.ytvideo <spec.json> [out_dir]
Writes video.mp4, thumbnail.jpg, captions.srt, youtube.txt (title, description with chapters, tags).
Needs: kokoro-onnx + model files in $KOKORO_DIR (kokoro-v1.0.onnx, voices-v1.0.bin), ffmpeg.
"""
import json
import os
import re
import subprocess
import sys

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter

from .creatives import cover, font, load_image
from .mystery import rf_badge

W, H = 1920, 1080
FPS = 30
BG = (10, 14, 18)
TORCH = (244, 138, 38)       # survivor torch orange
GOLD = (240, 196, 92)
WHITE = (255, 255, 255)
SOFT = (226, 222, 214)
GAP = 0.35                   # silence between beats (seconds)


# ---------------------------------------------------------------- images
class Imgs:
    def __init__(self, spec):
        self.spec, self.cache = spec, {}

    def get(self, key):
        if key not in self.cache:
            im = load_image(self.spec["img_base"] + self.spec["images"][key]).convert("RGB")
            crop = self.spec.get("crops", {}).get(key)
            if crop:  # e.g. cut a watermark off the edge
                l, t, r, b = crop
                im = im.crop((int(l * im.width), int(t * im.height), int(r * im.width), int(b * im.height)))
            self.cache[key] = im
        return self.cache[key]

    def face(self, key):
        """Cast posters: the portrait is the top ~55%, the name/age band below is cut off."""
        im = self.get(key)
        return im.crop((0, 0, im.width, int(im.height * self.spec.get("face_crop", 0.535))))


def _blur_bg(img, darken=175):
    bg = cover(img, (W, H), 0.3).filter(ImageFilter.GaussianBlur(26)).convert("RGBA")
    bg.alpha_composite(Image.new("RGBA", (W, H), BG + (darken,)))
    g = Image.linear_gradient("L").rotate(90).resize((W, H))  # darker on the left for text
    bg.paste(Image.new("RGBA", (W, H), BG + (255,)), (0, 0), g.point(lambda v: int(v * 0.55)))
    return bg


def _round(img, size, radius):
    im = cover(img, size, 0.3).convert("RGBA")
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


def _section(c, text):
    d = ImageDraw.Draw(c)
    f = font(26)
    w = d.textlength(text, font=f) + 44
    d.rounded_rectangle([70, 56, 70 + w, 106], radius=25, fill=TORCH)
    d.text((92, 66), text, font=f, fill=BG)


def _badge(c):
    bw = rf_badge(Image.new("RGBA", (W, 200)), 0, 0, 72)
    rf_badge(c, W - 60 - bw, H - 60 - 72, 72)


def _fit(d, text, max_w, start, min_size=40):
    s = start
    f = font(s)
    while d.textlength(text, font=f) > max_w and s > min_size:
        s -= 4
        f = font(s)
    return f


def _faces_row(c, I, people, y, d_size, names):
    d = ImageDraw.Draw(c)
    gap = 36
    total = len(people) * d_size + (len(people) - 1) * gap
    x = (W - total) // 2
    for p in people:
        d.ellipse([x - 7, y - 7, x + d_size + 7, y + d_size + 7], fill=TORCH)
        c.alpha_composite(_circle(I.face(p), d_size), (x, y))
        if names:
            nf = font(30)
            n = names.get(p, p.title())
            d.text((x + d_size / 2 - d.textlength(n, font=nf) / 2, y + d_size + 18), n, font=nf, fill=WHITE)
        x += d_size + gap


# ---------------------------------------------------------------- frames
def frame(spec, I, beat):
    v = beat["visual"]
    t = v["type"]
    names = spec.get("people", {})
    if t == "photo":
        c = cover(I.get(v["image"]), (W, H), v.get("focus", 0.4)).convert("RGBA")
        g = Image.linear_gradient("L").resize((W, H))
        c.paste(Image.new("RGBA", (W, H), BG + (255,)), (0, 0), g.point(lambda x: int(235 * max(0, (x - 90) / 165))))
        d = ImageDraw.Draw(c)
        hf = _fit(d, v["headline"], W - 160, 96)
        d.text((80, H - 300), v["headline"], font=hf, fill=WHITE)
        d.text((82, H - 180), v.get("sub", ""), font=font(40, False), fill=GOLD)
    elif t == "title":
        c = _blur_bg(I.get("group"), 190)
        d = ImageDraw.Draw(c)
        hf = _fit(d, v["headline"], W - 200, 120)
        d.text((W / 2 - d.textlength(v["headline"], font=hf) / 2, 190), v["headline"], font=hf, fill=WHITE)
        if v.get("sub"):
            sf_ = font(42, False)
            d.text((W / 2 - d.textlength(v["sub"], font=sf_) / 2, 350), v["sub"], font=sf_, fill=GOLD)
        n = len(v["faces"])
        size = 260 if n <= 3 else 220
        _faces_row(c, I, v["faces"], 470, size, names)
    elif t == "card":
        c = _blur_bg(I.get(v["person"]))
        d = ImageDraw.Draw(c)
        cx0, cy0, cw, ch = 110, 170, 640, 780
        d.rounded_rectangle([cx0 - 10, cy0 - 10, cx0 + cw + 10, cy0 + ch + 10], 40, fill=TORCH)
        c.alpha_composite(_round(I.face(v["person"]), (cw, ch), 32), (cx0, cy0))
        x = 840
        d = ImageDraw.Draw(c)
        d.text((x, 200), v["kicker"], font=font(38), fill=TORCH)
        bf = _fit(d, v["big"], W - x - 90, 112, 56)
        d.text((x, 258), v["big"], font=bf, fill=WHITE)
        y = 258 + int(bf.size * 1.35)
        for b in v.get("bullets", []):
            d.ellipse([x, y + 16, x + 18, y + 34], fill=GOLD)
            bfnt = _fit(d, b, W - x - 130, 46, 30)
            d.text((x + 40, y), b, font=bfnt, fill=SOFT)
            y += 82
    elif t == "stat":
        c = _blur_bg(I.get(v["faces"][0]) if v.get("faces") else I.get("group"), 195)
        d = ImageDraw.Draw(c)
        k = v["kicker"]
        kf = font(40)
        d.text((W / 2 - d.textlength(k, font=kf) / 2, 190), k, font=kf, fill=TORCH)
        bf = _fit(d, v["big"], W - 200, 170, 70)
        d.text((W / 2 - d.textlength(v["big"], font=bf) / 2, 260), v["big"], font=bf, fill=WHITE)
        lf = font(46, False)
        d.text((W / 2 - d.textlength(v["label"], font=lf) / 2, 280 + bf.size * 1.1), v["label"], font=lf, fill=GOLD)
        if v.get("faces"):
            _faces_row(c, I, v["faces"], 600, 230 if len(v["faces"]) <= 2 else 190, names)
    elif t == "list":
        c = _blur_bg(I.get("group"), 195)
        d = ImageDraw.Draw(c)
        n = len(v["people"])
        cw, ch, gap = 300, 400, 34
        x = (W - (n * cw + (n - 1) * gap)) // 2
        y = 230
        for i, (p, lab) in enumerate(zip(v["people"], v["labels"]), 1):
            d.rounded_rectangle([x - 8, y - 8, x + cw + 8, y + ch + 8], 30, fill=TORCH if i == 1 else (70, 70, 76))
            c.alpha_composite(_round(I.face(p), (cw, ch), 24), (x, y))
            d = ImageDraw.Draw(c)
            if v.get("numbered", True):
                d.ellipse([x + 14, y + 14, x + 84, y + 84], fill=TORCH, outline=WHITE, width=4)
                nf = font(42)
                d.text((x + 49 - d.textlength(str(i), font=nf) / 2, y + 22), str(i), font=nf, fill=WHITE)
            nm = names.get(p, p.title())
            d.text((x + cw / 2 - d.textlength(nm, font=font(40)) / 2, y + ch + 30), nm, font=font(40), fill=WHITE)
            d.text((x + cw / 2 - d.textlength(lab.upper(), font=font(26)) / 2, y + ch + 84), lab.upper(),
                   font=font(26), fill=GOLD if i > 1 else TORCH)
            x += cw + gap
    elif t == "duo":
        c = _blur_bg(I.get("group"), 195)
        d = ImageDraw.Draw(c)
        k = v["kicker"]
        d.text((W / 2 - d.textlength(k, font=font(44)) / 2, 150), k, font=font(44), fill=TORCH)
        cw, ch = 520, 600
        for i, (p, lab) in enumerate(zip(v["people"], v["labels"])):
            x = W // 2 - cw - 60 if i == 0 else W // 2 + 60
            d.rounded_rectangle([x - 8, 232, x + cw + 8, 240 + ch], 30, fill=(70, 70, 76))
            c.alpha_composite(_round(I.face(p), (cw, ch), 24), (x, 240))
            d = ImageDraw.Draw(c)
            nm = names.get(p, p.title())
            d.text((x + cw / 2 - d.textlength(nm, font=font(48)) / 2, 260 + ch), nm, font=font(48), fill=WHITE)
            lf = font(30, False)
            d.text((x + cw / 2 - d.textlength(lab, font=lf) / 2, 322 + ch), lab, font=lf, fill=GOLD)
    else:
        raise ValueError(t)
    if beat.get("section"):
        _section(c, beat["section"])
    _badge(c)
    return c.convert("RGB")


# ---------------------------------------------------------------- audio
def tts(spec, beats, workdir):
    from kokoro_onnx import Kokoro
    kd = os.environ.get("KOKORO_DIR", ".")
    k = Kokoro(os.path.join(kd, "kokoro-v1.0.onnx"), os.path.join(kd, "voices-v1.0.bin"))
    durs = []
    for i, b in enumerate(beats):
        path = os.path.join(workdir, f"vo_{i:02d}.wav")
        if not os.path.exists(path):
            say = b.get("say", b["text"])
            if "[[" in say:  # mixed: [[...]] spoken with Hindi pronunciation, the rest in the main language
                parts = re.split(r"(\[\[.*?\]\])", say)
                ph = " ".join(k.tokenizer.phonemize(pt[2:-2], "hi") if pt.startswith("[[") else
                              k.tokenizer.phonemize(pt, spec.get("lang", "en-us"))
                              for pt in parts if pt.strip())
                samples, sr = k.create(ph, voice=spec.get("voice", "am_michael"), speed=spec.get("speed", 1.05),
                                       is_phonemes=True)
            else:
                samples, sr = k.create(say, voice=spec.get("voice", "am_michael"), speed=spec.get("speed", 1.05),
                                       lang=spec.get("lang", "en-us"))
            pad = np.zeros(int(sr * GAP), dtype=samples.dtype)
            sf.write(path, np.concatenate([samples, pad]), sr)
        info = sf.info(path)
        durs.append(info.frames / info.samplerate)
    return durs


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


# ---------------------------------------------------------------- build
def _ts(sec, srt=False):
    h, m, s = int(sec // 3600), int(sec % 3600 // 60), sec % 60
    if srt:
        return f"{h:02d}:{m:02d}:{int(s):02d},{int((s % 1) * 1000):03d}"
    return f"{m}:{int(s):02d}" if h == 0 else f"{h}:{m:02d}:{int(s):02d}"


def thumbnail(spec, I, path):
    th = spec.get("thumbnail", {})
    c = _blur_bg(I.get("group"), 150)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([W * 0.35, -H * 0.2, W * 1.2, H * 1.2], fill=255)
    c.paste(Image.new("RGBA", (W, H), TORCH + (255,)), (0, 0), glow.filter(ImageFilter.GaussianBlur(160)).point(lambda v: int(v * 0.55)))
    d = ImageDraw.Draw(c)
    # big face of the pick on the right, two smaller challengers
    main, others = th.get("main", "sharonda"), th.get("others", ["jelly", "mike"])
    c.alpha_composite(_round(I.face(main), (760, 900), 40), (W - 760 - 80, 120))
    d.rounded_rectangle([W - 760 - 92, 108, W - 68, 1032], 48, outline=TORCH, width=14)
    for i, p in enumerate(others):
        x, y = 110 + i * 330, 640
        d.ellipse([x - 8, y - 8, x + 288, y + 288], fill=WHITE)
        c.alpha_composite(_circle(I.face(p), 280), (x, y))
    d = ImageDraw.Draw(c)
    l1, l2 = th.get("lines", ["WHO WINS", "SURVIVOR 51?"])
    for txt, y, col, size in ((l1, 110, WHITE, 150), (l2, 270, GOLD, 150)):
        f = _fit(d, txt, 920, size, 80)
        d.text((100, y), txt, font=f, fill=col, stroke_width=8, stroke_fill=BG)
    tag = th.get("tag", "OUR PICK")
    tf = font(64)
    tw = d.textlength(tag, font=tf) + 60
    d.rounded_rectangle([W - 760 - 80, 900, W - 760 - 80 + tw, 990], 20, fill=TORCH)
    d.text((W - 760 - 50, 908), tag, font=tf, fill=BG)
    c.convert("RGB").resize((1280, 720), Image.LANCZOS).save(path, "JPEG", quality=92)


def build(spec_path, out_dir="ready"):
    spec = json.load(open(spec_path))
    out = os.path.join(out_dir, "youtube-" + spec["slug"])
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
        z = "1+0.06*on/{}".format(max(n, 1))
        # slow push-in: render from a 2x upscale to avoid zoompan jitter
        run(["ffmpeg", "-y", "-loop", "1", "-i", png, "-vf",
             f"scale={W*2}:{H*2},zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n}:s={W}x{H}:fps={FPS},format=yuv420p",
             "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", clip])
        clips.append(clip)

    print("assemble…")
    lst = os.path.join(work, "clips.txt")
    with open(lst, "w") as fh:
        fh.writelines(f"file '{os.path.abspath(c)}'\n" for c in clips)
    alst = os.path.join(work, "vo.txt")
    with open(alst, "w") as fh:
        fh.writelines(f"file '{os.path.abspath(os.path.join(work, f'vo_{i:02d}.wav'))}'\n" for i in range(len(beats)))
    vo = os.path.join(work, "vo.wav")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", alst, "-c", "copy", vo])
    total = sum(durs)
    video = os.path.join(out, "video.mp4")
    music = spec.get("music")
    if music and os.path.exists(music):
        fade_out = max(0, total - 4)
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", vo, "-stream_loop", "-1", "-i", music,
             "-filter_complex",
             f"[2:a]volume=0.09,afade=t=in:d=2,afade=t=out:st={fade_out:.2f}:d=4[m];"
             f"[1:a]volume=1.0[v];[v][m]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}",
             "-movflags", "+faststart", video])
    else:
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", vo, "-c:v", "copy", "-c:a", "aac",
             "-b:a", "192k", "-shortest", "-movflags", "+faststart", video])

    # captions, chapters, thumbnail
    t = 0.0
    srt, chapters = [], []
    for i, (b, dur) in enumerate(zip(beats, durs), 1):
        srt.append(f"{i}\n{_ts(t, True)} --> {_ts(t + dur - GAP, True)}\n{b['text']}\n")
        if b.get("chapter"):
            chapters.append(f"{_ts(t)} {b['chapter']}")
        t += dur
    open(os.path.join(out, "captions.srt"), "w").write("\n".join(srt))
    thumbnail(spec, I, os.path.join(out, "thumbnail.jpg"))
    yt = spec.get("youtube", {})
    with open(os.path.join(out, "youtube.txt"), "w") as fh:
        fh.write("TITLE\n" + yt.get("title", "") + "\n\nDESCRIPTION\n" + yt.get("description", "").strip() +
                 "\n\nChapters\n" + "\n".join(chapters) + "\n\n" + yt.get("footer", "").strip() +
                 "\n\nTAGS\n" + ", ".join(yt.get("tags", [])) + "\n")
    print(out, f"{total:.1f}s")
    return out


if __name__ == "__main__":
    build(*sys.argv[1:])
