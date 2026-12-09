"""Builds the 9:16 reel: Ken Burns photo backgrounds, animated text cards, crossfades, music (ffmpeg)."""
import glob
import hashlib
import os
import re
import subprocess

from . import config

FPS = 30
XFADE = 0.4
TEXT_IN_AT, TEXT_IN_DUR, TEXT_RISE = 0.25, 0.45, 90  # text card slides up 90px while fading in


# Headlines about crime/medical/action dramas get tense cinematic music; everything else gets upbeat pop.
CINEMATIC = re.compile(r"\b(ncis|fbi|csi|chicago (med|fire|p\.?d\.?)|fire country|marshals|yellowstone|police|"
                       r"crime|murder|killer|thriller|strike force|sheriff|law & order|swat|s\.w\.a\.t|tracker|"
                       r"reacher|war|heist|mystery|investigation|detective|horror|sons of anarchy)\b", re.I)


def mood_for(title: str) -> str:
    return "cinematic" if CINEMATIC.search(title or "") else "upbeat"


def _tracks(folder: str) -> list[str]:
    return sorted(glob.glob(os.path.join(folder, "*.mp3")) + glob.glob(os.path.join(folder, "*.m4a")))


def pick_music(seed: str, mood: str = "upbeat") -> str | None:
    """MUSIC_PATH is a file, or a folder of tracks, optionally split into mood subfolders
    (upbeat/, cinematic/). The same article always gets the same track."""
    p = config.MUSIC_PATH
    if p and os.path.isfile(p):
        return p
    if not (p and os.path.isdir(p)):
        return None
    tracks = _tracks(os.path.join(p, mood)) or _tracks(p) or \
        [t for sub in sorted(glob.glob(os.path.join(p, "*/"))) for t in _tracks(sub)]
    if not tracks:
        return None
    return tracks[int(hashlib.sha1(seed.encode()).hexdigest(), 16) % len(tracks)]


def build_reel(layers: list[dict], out_path: str, seed: str = "", mood: str = "upbeat") -> str:
    durs = [L["dur"] for L in layers]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for L in layers:
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{L['dur']}", "-i", L["bg"]]
        cmd += ["-loop", "1", "-framerate", str(FPS), "-t", f"{L['dur']}", "-i", L["fg"]]
    music = pick_music(seed, mood)
    print(f"  music: {os.path.basename(music) if music else 'none (add tracks to assets/music/)'} ({mood})")
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    audio_idx = 2 * len(layers)

    parts = []
    for i, dur in enumerate(durs):
        frames = int(dur * FPS) + 1
        zoom = "min(1.0+0.0007*on,1.10)" if i % 2 == 0 else "max(1.10-0.0007*on,1.0)"
        parts.append(f"[{2 * i}:v]scale=2160:3840,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                     f":d={frames}:s=1080x1920:fps={FPS},setsar=1,trim=duration={dur}[b{i}]")
        parts.append(f"[{2 * i + 1}:v]format=rgba,fade=t=in:st={TEXT_IN_AT}:d={TEXT_IN_DUR}:alpha=1[f{i}]")
        rise = f"if(lt(t,{TEXT_IN_AT}),{TEXT_RISE},max(0,{TEXT_RISE}-{TEXT_RISE}*(t-{TEXT_IN_AT})/{TEXT_IN_DUR}))"
        parts.append(f"[b{i}][f{i}]overlay=x=0:y='{rise}':shortest=1,format=yuv420p,setpts=PTS-STARTPTS[v{i}]")

    last, offset = "v0", durs[0]
    for i in range(1, len(durs)):
        offset -= XFADE
        parts.append(f"[{last}][v{i}]xfade=transition=fade:duration={XFADE}:offset={offset:.3f}[x{i}]")
        last, offset = f"x{i}", offset + durs[i]
    total = sum(durs) - XFADE * (len(durs) - 1)
    parts.append(f"[{audio_idx}:a]atrim=0:{total:.3f},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:d=0.4,afade=t=out:st={total - 1.5:.3f}:d=1.5,volume=0.85[a]")

    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", "[a]",
            "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-t", f"{total:.3f}", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path
