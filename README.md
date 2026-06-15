# MP4 to GIF Studio

## Introduction

**MP4 to GIF Studio** is a lightweight desktop tool for converting video files into optimized GIFs.

This project was designed for creating clean and compressed GIF demos for GitHub README files, portfolio projects, and technical documentation. Instead of using a simple one-line FFmpeg command, this tool provides a small desktop interface with video preview, time-range selection, FPS control, scale control, quality presets, and target-size assisted optimization.

The core idea is simple:

> Select a video, preview it, choose the time range, adjust GIF settings, and export an optimized `.gif`.

![Demo](public/demo.gif)

---

## Version Status

### 2026.06.15 - v1.0.0

Current version supports:

| Feature                             | Status      |
| ----------------------------------- | ----------- |
| Desktop UI                          | ✅ Supported |
| MP4 / MOV / MKV / AVI input         | ✅ Supported |
| Video preview player                | ✅ Supported |
| Preview progress bar                | ✅ Supported |
| Play / Pause / Stop controls        | ✅ Supported |
| Input file selection                | ✅ Supported |
| Output path and filename selection  | ✅ Supported |
| Full video duration detection       | ✅ Supported |
| Time range selection                | ✅ Supported |
| FPS adjustment                      | ✅ Supported |
| Scale percentage adjustment         | ✅ Supported |
| Quality presets                     | ✅ Supported |
| Target size input                   | ✅ Supported |
| KB / MB target size unit            | ✅ Supported |
| Auto parameter configuration        | ✅ Supported |
| Auto-fit target size conversion     | ✅ Supported |
| FFmpeg palette-based GIF generation | ✅ Supported |
| Windows EXE packaging               | ✅ Supported |
| Drag-and-drop input                 | 🚧 Planned  |
| GIF preview after export            | 🚧 Planned  |
| One-file portable EXE               | 🚧 Planned  |

---

## Structure

```txt
mp4-to-gif-studio/
├── app.py
├── requirements.txt
├── README.md
├── build_exe.bat
├── build_exe.sh
├── src/
│   ├── __init__.py
│   ├── main_window.py
│   ├── converter.py
│   ├── optimizer.py
│   ├── ffmpeg_runner.py
│   └── utils.py
├── tools/
│   └── ffmpeg/
│       ├── ffmpeg.exe
│       └── ffprobe.exe
├── public/
│   └── demo.gif
├── assets/
├── output/
└── screenshots/
```

### File Overview

| File                   | Description                                                                  |
| ---------------------- | ---------------------------------------------------------------------------- |
| `app.py`               | Application entry point                                                      |
| `src/main_window.py`   | PySide6 desktop UI, video preview, player controls, and user interactions    |
| `src/converter.py`     | MP4-to-GIF conversion logic using FFmpeg                                     |
| `src/optimizer.py`     | Target-size optimization strategy                                            |
| `src/ffmpeg_runner.py` | FFmpeg subprocess execution wrapper                                          |
| `src/utils.py`         | Path handling, file size utilities, time conversion, FFmpeg / FFprobe lookup |
| `tools/ffmpeg/`        | Local FFmpeg and FFprobe binaries for development and EXE packaging          |
| `output/`              | Default output directory for generated GIF files                             |
| `public/demo.gif`      | README demo animation                                                        |

---

## Tech Stack

### Frontend

<p>
  <img src="https://img.shields.io/badge/Qt-41CD52?style=for-the-badge&logo=qt&logoColor=white" />
</p>

### Backend

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" />
  <img src="https://img.shields.io/badge/Windows-0078D4?style=for-the-badge&logo=windows11&logoColor=white" />
</p>

### Core

<p>
  <img src="https://img.shields.io/badge/FFmpeg-007808?style=for-the-badge&logo=ffmpeg&logoColor=white" />
</p>

The core conversion pipeline is built around **FFmpeg**. The project uses a palette-based GIF generation workflow instead of directly converting videos to GIFs. This improves GIF color quality by first generating a GIF palette and then applying that palette during final GIF encoding.

The basic conversion flow is:

```txt
Input Video
    ↓
Read duration with FFprobe
    ↓
Select time range
    ↓
Apply FPS / Scale / Quality settings
    ↓
Generate GIF palette
    ↓
Encode optimized GIF
    ↓
Output .gif
```

For target-size optimization, the application tries different combinations of:

```txt
FPS
Scale percentage
Quality preset
Palette color limit
Dithering strategy
```

The goal is to produce a GIF that is close to the expected file size while keeping the output visually usable.

---

## Usage

### 1. Clone the Project

```bash
git clone <your-repository-url>
cd mp4-to-gif-studio
```

---

### 2. Create a Virtual Environment

#### Git Bash

```bash
python -m venv .venv
source .venv/Scripts/activate
```

#### PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\activate
```

---

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

---

### 4. Prepare FFmpeg and FFprobe

Place the following files into `tools/ffmpeg/`:

```txt
tools/ffmpeg/ffmpeg.exe
tools/ffmpeg/ffprobe.exe
```

Expected structure:

```txt
tools/
└── ffmpeg/
    ├── ffmpeg.exe
    └── ffprobe.exe
```

`ffmpeg.exe` is used for GIF conversion.
`ffprobe.exe` is used for reading video duration.

---

### 5. Run the Application

```bash
python app.py
```

---

### 6. Convert a Video to GIF

1. Click **Browse** in the Input section.
2. Select an MP4 / MOV / MKV / AVI video.
3. Preview the video on the right-side player.
4. Adjust the preview progress bar if needed.
5. Set the output GIF path and filename.
6. Adjust GIF settings:

   * FPS
   * Scale
   * Quality
7. Adjust the time range:

   * Start time
   * End time
8. Optional: enable **Auto Fit Target Size**.
9. Enter the target size and choose `KB` or `MB`.
10. Click **Convert to GIF**.

---

### 7. Build Windows EXE

Make sure `pyinstaller` is included in `requirements.txt`:

```txt
PySide6
pyinstaller
```

Then run:

```bat
build_exe.bat
```

The executable will be generated at:

```txt
dist/
└── MP4ToGIFStudio/
    └── MP4ToGIFStudio.exe
```

Run:

```txt
dist\MP4ToGIFStudio\MP4ToGIFStudio.exe
```

---

## References

[1] FFmpeg Developers, “FFmpeg Filters Documentation,” *FFmpeg Official Documentation*. [Online]. Available: https://ffmpeg.org/ffmpeg-filters.html. Accessed: Jun. 15, 2026.

[2] FFmpeg Developers, “FFmpeg Documentation,” *FFmpeg Official Documentation*. [Online]. Available: https://ffmpeg.org/ffmpeg.html. Accessed: Jun. 15, 2026.

[3] The Qt Company, “Qt for Python & PyInstaller,” *Qt for Python Documentation*. [Online]. Available: https://doc.qt.io/qtforpython-6/deployment/deployment-pyinstaller.html. Accessed: Jun. 15, 2026.

[4] The Qt Company, “QVideoWidget Class,” *Qt 6 Documentation*. [Online]. Available: https://doc.qt.io/qt-6/qvideowidget.html. Accessed: Jun. 15, 2026.

[5] PyInstaller Development Team, “Using PyInstaller,” *PyInstaller Documentation*. [Online]. Available: https://pyinstaller.org/en/stable/usage.html. Accessed: Jun. 15, 2026.
