"""Turns the reel slides into a 9:16 MP4 with slow zooms and crossfades (ffmpeg)."""
import os
import subprocess

from . import config

FPS = 30
DURATIONS = [3.6, 3.4, 3.4, 3.4, 3.2]   # hook, 3 facts, CTA
XFADE = 0.45


def build_reel(slides: list[str], out_path: str) -> str:
    durs = (DURATIONS + [3.2] * len(slides))[: len(slides)]
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    for p, dur in zip(slides, durs):
        cmd += ["-loop", "1", "-t", f"{dur}", "-i", p]
    music = config.MUSIC_PATH if config.MUSIC_PATH and os.path.exists(config.MUSIC_PATH) else None
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
    audio_idx = len(slides)

    parts = []
    for i, dur in enumerate(durs):
        frames = int(dur * FPS)
        # alternate zoom-in / zoom-out for movement; upscale first to avoid zoompan jitter
        zoom = "min(1.0+0.0009*on,1.09)" if i % 2 == 0 else "max(1.09-0.0009*on,1.0)"
        parts.append(
            f"[{i}:v]scale=2160:3840,zoompan=z='{zoom}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            f":d={frames}:s=1080x1920:fps={FPS},setsar=1,format=yuv420p[v{i}]"
        )
    last, offset = "v0", durs[0]
    for i in range(1, len(durs)):
        offset -= XFADE
        parts.append(f"[{last}][v{i}]xfade=transition=fade:duration={XFADE}:offset={offset:.3f}[x{i}]")
        last = f"x{i}"
        offset += durs[i]
    total = sum(durs) - XFADE * (len(durs) - 1)
    afilter = f"[{audio_idx}:a]atrim=0:{total:.3f},afade=t=out:st={total - 1.2:.3f}:d=1.2,volume=0.8[a]"
    parts.append(afilter)

    cmd += ["-filter_complex", ";".join(parts), "-map", f"[{last}]", "-map", "[a]",
            "-c:v", "libx264", "-profile:v", "high", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
            "-t", f"{total:.3f}", "-movflags", "+faststart", out_path]
    subprocess.run(cmd, check=True)
    return out_path
