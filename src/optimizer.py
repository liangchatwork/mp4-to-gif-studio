from pathlib import Path

from src.converter import convert_mp4_to_gif
from src.utils import get_file_size_bytes, normalize_gif_path


def build_candidate_presets(
    current_fps: int,
    current_scale_percent: int,
    current_quality: str,
) -> list[dict]:
    raw_presets = [
        {
            "fps": current_fps,
            "scale_percent": current_scale_percent,
            "quality": current_quality,
        },
        {"fps": 18, "scale_percent": 100, "quality": "high"},
        {"fps": 15, "scale_percent": 100, "quality": "high"},
        {"fps": 12, "scale_percent": 90, "quality": "medium"},
        {"fps": 10, "scale_percent": 80, "quality": "medium"},
        {"fps": 8, "scale_percent": 70, "quality": "medium"},
        {"fps": 8, "scale_percent": 60, "quality": "low"},
        {"fps": 6, "scale_percent": 50, "quality": "low"},
        {"fps": 5, "scale_percent": 40, "quality": "low"},
        {"fps": 4, "scale_percent": 35, "quality": "low"},
    ]

    unique = []
    seen = set()

    for preset in raw_presets:
        key = (
            preset["fps"],
            preset["scale_percent"],
            preset["quality"],
        )

        if key in seen:
            continue

        seen.add(key)
        unique.append(preset)

    return unique


def cleanup_temp_files(folder: Path, prefix: str, keep: Path | None = None):
    keep_resolved = keep.resolve() if keep else None

    for path in folder.glob(f"{prefix}*.gif"):
        if keep_resolved and path.resolve() == keep_resolved:
            continue

        try:
            path.unlink()
        except OSError:
            pass


def auto_optimize_to_target_size(
    input_path: str | Path,
    output_path: str | Path,
    target_bytes: int,
    start_time: str,
    end_time: str,
    current_fps: int,
    current_scale_percent: int,
    current_quality: str,
    progress_callback=None,
) -> dict:
    input_path = Path(input_path)
    output_path = normalize_gif_path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    presets = build_candidate_presets(
        current_fps=current_fps,
        current_scale_percent=current_scale_percent,
        current_quality=current_quality,
    )

    temp_prefix = f".{output_path.stem}_auto_"

    best_path = None
    best_size = None
    best_preset = None

    for index, preset in enumerate(presets):
        if progress_callback:
            progress_callback(
                int((index / len(presets)) * 95),
                (
                    f"Trying {preset['fps']} FPS / "
                    f"{preset['scale_percent']}% / "
                    f"{preset['quality']}..."
                ),
            )

        temp_path = output_path.parent / (
            f"{temp_prefix}"
            f"{index}_"
            f"{preset['fps']}fps_"
            f"{preset['scale_percent']}scale_"
            f"{preset['quality']}.gif"
        )

        result_path = convert_mp4_to_gif(
            input_path=input_path,
            output_path=temp_path,
            fps=preset["fps"],
            scale_percent=preset["scale_percent"],
            quality=preset["quality"],
            start_time=start_time,
            end_time=end_time,
        )

        size_bytes = get_file_size_bytes(result_path)

        if best_size is None or abs(target_bytes - size_bytes) < abs(target_bytes - best_size):
            best_size = size_bytes
            best_path = result_path
            best_preset = preset

        if size_bytes <= target_bytes:
            if output_path.exists():
                output_path.unlink()

            result_path.rename(output_path)

            cleanup_temp_files(
                folder=output_path.parent,
                prefix=temp_prefix,
                keep=output_path,
            )

            if progress_callback:
                progress_callback(100, "Auto Fit completed.")

            return {
                "path": output_path,
                "size_bytes": size_bytes,
                "target_bytes": target_bytes,
                "matched": True,
                "preset": preset,
            }

    if best_path is None:
        raise RuntimeError("Auto Fit failed. No GIF was generated.")

    if output_path.exists():
        output_path.unlink()

    best_path.rename(output_path)

    cleanup_temp_files(
        folder=output_path.parent,
        prefix=temp_prefix,
        keep=output_path,
    )

    final_size = get_file_size_bytes(output_path)

    if progress_callback:
        progress_callback(100, "Auto Fit completed with best effort.")

    return {
        "path": output_path,
        "size_bytes": final_size,
        "target_bytes": target_bytes,
        "matched": final_size <= target_bytes,
        "preset": best_preset,
    }