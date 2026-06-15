from pathlib import Path

from src.ffmpeg_runner import run_ffmpeg
from src.utils import (
    get_ffmpeg_path,
    normalize_gif_path,
    hms_to_seconds,
    seconds_to_ffmpeg_time,
)


QUALITY_PRESETS = {
    "high": {
        "dither": "sierra2_4a",
        "palette_stats_mode": "diff",
        "max_colors": 256,
    },
    "medium": {
        "dither": "sierra2",
        "palette_stats_mode": "full",
        "max_colors": 160,
    },
    "low": {
        "dither": "bayer:bayer_scale=5",
        "palette_stats_mode": "diff",
        "max_colors": 96,
    },
}


def build_time_args(start_time: str, end_time: str) -> tuple[list[str], list[str]]:
    start_seconds = hms_to_seconds(start_time)
    end_seconds = hms_to_seconds(end_time)

    if end_seconds <= start_seconds:
        raise ValueError("End time must be greater than start time.")

    duration = end_seconds - start_seconds

    pre_input_args = ["-ss", seconds_to_ffmpeg_time(start_seconds)]
    post_input_args = ["-t", seconds_to_ffmpeg_time(duration)]

    return pre_input_args, post_input_args


def build_base_filter(fps: int, scale_percent: int) -> str:
    filters = [f"fps={fps}"]

    if scale_percent != 100:
        filters.append(
            f"scale=trunc(iw*{scale_percent}/100/2)*2:"
            f"trunc(ih*{scale_percent}/100/2)*2:flags=lanczos"
        )

    return ",".join(filters)


def convert_mp4_to_gif(
    input_path: str | Path,
    output_path: str | Path,
    fps: int = 12,
    scale_percent: int = 100,
    quality: str = "medium",
    start_time: str = "00:00:00",
    end_time: str = "00:00:10",
) -> Path:
    input_path = Path(input_path)
    output_path = normalize_gif_path(output_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    quality = quality.lower()

    if quality not in QUALITY_PRESETS:
        raise ValueError(f"Unsupported quality preset: {quality}")

    if fps <= 0:
        raise ValueError("FPS must be greater than 0.")

    if scale_percent <= 0:
        raise ValueError("Scale percent must be greater than 0.")

    output_path.parent.mkdir(parents=True, exist_ok=True)

    ffmpeg = get_ffmpeg_path()
    palette_path = output_path.with_suffix(".palette.png")

    preset = QUALITY_PRESETS[quality]
    base_filter = build_base_filter(fps=fps, scale_percent=scale_percent)
    pre_input_args, post_input_args = build_time_args(start_time, end_time)

    palette_filter = (
        f"{base_filter},"
        f"palettegen=max_colors={preset['max_colors']}:"
        f"stats_mode={preset['palette_stats_mode']}"
    )

    palette_command = [
        ffmpeg,
        *pre_input_args,
        "-i",
        str(input_path),
        *post_input_args,
        "-vf",
        palette_filter,
        "-y",
        str(palette_path),
    ]

    run_ffmpeg(palette_command)

    gif_filter = (
        f"{base_filter}[x];"
        f"[x][1:v]paletteuse=dither={preset['dither']}"
    )

    gif_command = [
        ffmpeg,
        *pre_input_args,
        "-i",
        str(input_path),
        "-i",
        str(palette_path),
        *post_input_args,
        "-lavfi",
        gif_filter,
        "-y",
        str(output_path),
    ]

    try:
        run_ffmpeg(gif_command)
    finally:
        if palette_path.exists():
            palette_path.unlink()

    return output_path