import sys
import subprocess


def run_ffmpeg(command: list[str]) -> subprocess.CompletedProcess:
    startupinfo = None

    if sys.platform == "win32":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    result = subprocess.run(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        startupinfo=startupinfo,
    )

    if result.returncode != 0:
        error_message = result.stderr.strip() or "Unknown FFmpeg error."
        raise RuntimeError(error_message)

    return result