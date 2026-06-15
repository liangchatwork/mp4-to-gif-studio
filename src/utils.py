import re
import sys
import shutil
import subprocess
from pathlib import Path


def get_project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent

    return Path(__file__).resolve().parents[1]


def resource_path(relative_path: str) -> Path:
    if hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / relative_path

    return get_project_root() / relative_path


def get_ffmpeg_path() -> str:
    bundled_ffmpeg = resource_path("tools/ffmpeg/ffmpeg.exe")

    if bundled_ffmpeg.exists():
        return str(bundled_ffmpeg)

    system_ffmpeg = shutil.which("ffmpeg")

    if system_ffmpeg:
        return system_ffmpeg

    raise FileNotFoundError(
        "FFmpeg not found.\n\n"
        "Please install FFmpeg and add it to PATH, "
        "or place ffmpeg.exe at tools/ffmpeg/ffmpeg.exe."
    )


def get_ffprobe_path() -> str | None:
    bundled_ffprobe = resource_path("tools/ffmpeg/ffprobe.exe")

    if bundled_ffprobe.exists():
        return str(bundled_ffprobe)

    system_ffprobe = shutil.which("ffprobe")

    if system_ffprobe:
        return system_ffprobe

    ffmpeg_path = Path(get_ffmpeg_path())
    sibling_ffprobe = ffmpeg_path.with_name("ffprobe.exe")

    if sibling_ffprobe.exists():
        return str(sibling_ffprobe)

    return None


def get_video_duration_seconds(video_path: str | Path) -> int | None:
    ffprobe = get_ffprobe_path()

    if ffprobe is None:
        return None

    command = [
        ffprobe,
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    if result.returncode != 0:
        return None

    try:
        duration = float(result.stdout.strip())
    except ValueError:
        return None

    if duration <= 0:
        return None

    return max(1, int(round(duration)))


def ensure_output_dir() -> Path:
    output_dir = get_project_root() / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def sanitize_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|]', "_", name)
    name = name.strip()
    return name or "output"


def normalize_gif_path(path: str | Path) -> Path:
    path = Path(path)

    if path.suffix.lower() != ".gif":
        path = path.with_suffix(".gif")

    return path


def build_default_output_path(input_path: str | Path) -> Path:
    input_path = Path(input_path)
    return ensure_output_dir() / f"{sanitize_filename(input_path.stem)}.gif"


def get_file_size_bytes(path: str | Path) -> int:
    return Path(path).stat().st_size


def format_file_size(path_or_bytes) -> str:
    if isinstance(path_or_bytes, (str, Path)):
        size_bytes = get_file_size_bytes(path_or_bytes)
    else:
        size_bytes = int(path_or_bytes)

    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.2f} KB"

    return f"{size_bytes / (1024 * 1024):.2f} MB"


def size_to_bytes(value: float, unit: str) -> int:
    unit = unit.upper().strip()

    if unit == "KB":
        return int(value * 1024)

    if unit == "MB":
        return int(value * 1024 * 1024)

    raise ValueError(f"Unsupported size unit: {unit}")


def hms_to_seconds(text: str) -> int:
    parts = text.strip().split(":")

    if len(parts) != 3:
        raise ValueError("Time format must be HH:MM:SS.")

    hours, minutes, seconds = [int(p) for p in parts]

    if minutes < 0 or minutes > 59:
        raise ValueError("Minutes must be between 0 and 59.")

    if seconds < 0 or seconds > 59:
        raise ValueError("Seconds must be between 0 and 59.")

    return hours * 3600 + minutes * 60 + seconds


def seconds_to_hms(seconds: int) -> str:
    seconds = max(0, int(seconds))

    hours = seconds // 3600
    seconds %= 3600

    minutes = seconds // 60
    seconds %= 60

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def seconds_to_ffmpeg_time(seconds: int) -> str:
    return seconds_to_hms(seconds)