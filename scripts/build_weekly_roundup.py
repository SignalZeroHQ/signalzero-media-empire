"""Weekly 16:9 Tech & AI Roundup auto-stitcher (INR 0.00, local FFmpeg).

Repurposes your latest 3-7 archived 9:16 Shorts into a single crisp 1920x1080
horizontal video (blurred ambient pillarbox + sharp centered vertical Short + clean
title intro card) for higher-RPM long-form YouTube uploads.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.agents import _load_font, _wrap_text
from app.config import OUTPUT_DIR


def make_title_card(title: str, subtitle: str, out_path: Path) -> None:
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h), "#0B1020")
    draw = ImageDraw.Draw(img, "RGBA")
    draw.ellipse([-200, -180, 900, 920], fill="#00E5FF22")
    draw.ellipse([1100, 200, 2120, 1220], fill="#7C4DFF28")
    draw.rectangle([120, 260, 260, 272], fill="#00E5FF")
    f_tag = _load_font(34, bold=True, family="mono")
    f_big = _load_font(96, bold=True, family="geo")
    f_sub = _load_font(44, bold=False, family="sans")
    draw.text((120, 200), "SIGNALZERO   //   WEEKLY ROUNDUP", font=f_tag, fill="#00E5FF")
    y = 320
    for ln in _wrap_text(draw, title.upper(), f_big, 1520)[:2]:
        draw.text((120, y), ln, font=f_big, fill="#FFFFFF")
        y += 112
    y += 28
    for sl in _wrap_text(draw, subtitle, f_sub, 1460)[:3]:
        draw.text((120, y), sl, font=f_sub, fill="#CBD5E1")
        y += 62
    img.save(str(out_path))


def convert_short_to_16x9(short_mp4: Path, out_mp4: Path) -> None:
    vf = (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,boxblur=24:6,eq=brightness=-0.18[bgb];"
        "[fg]scale=-1:1080[fgp];"
        "[bgb][fgp]overlay=(W-w)/2:(H-h)/2,format=yuv420p[v]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(short_mp4),
            "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
            "-c:v", "libx264", "-preset", "veryfast", "-r", "30",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
            str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def render_static_card(png_path: Path, out_mp4: Path, duration: float = 3.2) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loop", "1", "-i", str(png_path),
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-t", f"{duration:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            str(out_mp4),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def build_roundup(max_clips: int = 5, out_path: Path | None = None) -> Path:
    videos_dir = OUTPUT_DIR / "videos"
    if not videos_dir.exists():
        raise FileNotFoundError(f"No archived videos folder found at {videos_dir}")
    shorts = sorted(
        (d / "short_9x16.mp4" for d in videos_dir.iterdir() if d.is_dir() and (d / "short_9x16.mp4").exists()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )[:max_clips]
    if not shorts:
        raise FileNotFoundError("No archived short_9x16.mp4 files found to stitch.")
    shorts = list(reversed(shorts))

    tmp = OUTPUT_DIR / "_tmp_roundup"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True, exist_ok=True)
    segments = []

    intro_png = tmp / "intro.png"
    make_title_card(
        "THIS WEEK IN AI & TECH",
        f"{len(shorts)} quick briefings covering cybersecurity, local AI, and industry shifts.",
        intro_png,
    )
    intro_mp4 = tmp / "seg_00_intro.mp4"
    render_static_card(intro_png, intro_mp4, duration=3.0)
    segments.append(intro_mp4)

    for idx, sp in enumerate(shorts, start=1):
        seg = tmp / f"seg_{idx:02d}.mp4"
        print(f"[Roundup] Converting {sp.parent.name} -> 16:9...", flush=True)
        convert_short_to_16x9(sp, seg)
        segments.append(seg)

    outro_png = tmp / "outro.png"
    make_title_card(
        "THANKS FOR WATCHING",
        "Subscribe to SignalZero for daily Shorts and weekly AI & Tech roundups.",
        outro_png,
    )
    outro_mp4 = tmp / "seg_99_outro.mp4"
    render_static_card(outro_png, outro_mp4, duration=3.0)
    segments.append(outro_mp4)

    concat_txt = tmp / "concat.txt"
    concat_txt.write_text("\n".join(f"file '{s.resolve().as_posix()}'" for s in segments), encoding="utf-8")

    final_out = out_path or (OUTPUT_DIR / "weekly_roundup_16x9.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            str(final_out),
        ],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"WEEKLY_ROUNDUP_OK: {final_out} ({final_out.stat().st_size // 1024} KB, {len(shorts)} Shorts stitched)", flush=True)
    return final_out


def main() -> None:
    parser = argparse.ArgumentParser(description="Stitch recent 9:16 Shorts into a 16:9 weekly roundup MP4.")
    parser.add_argument("--clips", type=int, default=5, help="Number of recent Shorts to stitch (default 5)")
    args = parser.parse_args()
    build_roundup(max_clips=max(1, min(10, args.clips)))


if __name__ == "__main__":
    main()
