from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


def find_ffmpeg() -> str | None:
    found = shutil.which("ffmpeg")
    if found:
        return found
    # Check common Windows WinGet install paths
    local_app = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
    if local_app.exists():
        for exe in local_app.glob("**/ffmpeg.exe"):
            return str(exe)
    return None


def find_ffprobe() -> str | None:
    found = shutil.which("ffprobe")
    if found:
        return found
    ffmpeg = find_ffmpeg()
    if ffmpeg:
        sibling = Path(ffmpeg).with_name("ffprobe.exe")
        if sibling.exists():
            return str(sibling)
    return None


def probe_duration(video_path: Path) -> float | None:
    ffprobe = find_ffprobe()
    if not ffprobe or not video_path.exists():
        return None
    try:
        proc = subprocess.run(
            [
                ffprobe,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        raw = proc.stdout.strip()
        return round(float(raw), 2) if raw else None
    except Exception:
        return None


def generate_thumbnail(video_path: Path, thumb_path: Path, at_seconds: float = 1.5) -> bool:
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not video_path.exists():
        return False
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                f"{at_seconds:.2f}",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=640:-1",
                str(thumb_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        if proc.returncode == 0 and thumb_path.exists():
            return True
        # Retry at 0.0s if the clip is shorter than at_seconds
        proc2 = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-ss",
                "0",
                "-i",
                str(video_path),
                "-frames:v",
                "1",
                "-vf",
                "scale=640:-1",
                str(thumb_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
        return proc2.returncode == 0 and thumb_path.exists()
    except Exception:
        return False


def convert_to_mp4(input_path: Path, output_path: Path) -> bool:
    ffmpeg = find_ffmpeg()
    if not ffmpeg or not input_path.exists():
        return False
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(input_path),
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-an",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        return proc.returncode == 0 and output_path.exists()
    except Exception:
        return False


def generate_demo_placeholder_video(
    output_path: Path,
    title: str,
    duration_seconds: float,
    accent_hex: str = "0x1e293b",
) -> bool:
    """
    Creates a lightweight playable MP4 placeholder via ffmpeg so the HTML5 Studio player
    (seeking, speed controls, loop-phrase, live caption overlays) works out of the box offline.
    Replace with real consented ASL videos for your final hackathon demo!
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return False
    if output_path.exists():
        return True
    output_path.parent.mkdir(parents=True, exist_ok=True)
    safe_title = title.replace(":", " -").replace("'", "")
    vf = (
        f"drawbox=x=24:y=24:w=iw-48:h=ih-48:color=white@0.12:t=2,"
        f"drawtext=text='DEMO ASL VIDEO PLACEHOLDER':x=(w-text_w)/2:y=90:fontsize=20:fontcolor=0x94a3b8,"
        f"drawtext=text='{safe_title}':x=(w-text_w)/2:y=145:fontsize=30:fontcolor=white,"
        f"drawtext=text='Timecode %{{pts\\:hms}}':x=(w-text_w)/2:y=235:fontsize=36:fontcolor=0x38bdf8,"
        f"drawtext=text='Drop a real ASL .mp4 or paste a URL to index with IRIS 5':x=(w-text_w)/2:y=320:fontsize=18:fontcolor=0xcbd5e1"
    )
    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                f"color=c={accent_hex}:s=960x540:r=15:d={duration_seconds:.1f}",
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=45,
            check=False,
        )
        return proc.returncode == 0 and output_path.exists()
    except Exception:
        return False


def compress_for_sign_speak(
    input_path: Path,
    output_path: Path,
    max_mb: float = 12.0,
) -> Path:
    """
    If a video exceeds max_mb, creates a lightweight 720p H.264 video-only copy
    so base64 uploads to Sign-Speak stay fast and well below HTTP payload limits.
    Returns output_path if compressed, otherwise returns input_path unchanged.
    """
    if not input_path.exists():
        return input_path
    size_mb = input_path.stat().st_size / (1024 * 1024)
    if size_mb <= max_mb:
        return input_path

    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return input_path

    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        proc = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(input_path),
                "-vf",
                "scale='min(1280,iw)':-2",
                "-c:v",
                "libx264",
                "-crf",
                "25",
                "-preset",
                "veryfast",
                "-pix_fmt",
                "yuv420p",
                "-an",
                "-movflags",
                "+faststart",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        if proc.returncode == 0 and output_path.exists() and output_path.stat().st_size < input_path.stat().st_size:
            return output_path
    except Exception:
        pass
    return input_path
