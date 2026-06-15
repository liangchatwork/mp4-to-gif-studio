@echo off
setlocal

echo ========================================
echo  Building MP4 to GIF Studio
echo ========================================
echo.

REM Move to project root
cd /d "%~dp0"

REM Check virtual environment
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found.
    echo Please run:
    echo python -m venv .venv
    echo .venv\Scripts\activate
    echo pip install -r requirements.txt
    pause
    exit /b 1
)

REM Check ffmpeg
if not exist "tools\ffmpeg\ffmpeg.exe" (
    echo [ERROR] tools\ffmpeg\ffmpeg.exe not found.
    echo Please put ffmpeg.exe into tools\ffmpeg\
    pause
    exit /b 1
)

REM Check ffprobe
if not exist "tools\ffmpeg\ffprobe.exe" (
    echo [ERROR] tools\ffmpeg\ffprobe.exe not found.
    echo Please put ffprobe.exe into tools\ffmpeg\
    pause
    exit /b 1
)

echo [1/4] Activating virtual environment...
call ".venv\Scripts\activate"

echo [2/4] Cleaning old build files...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del /q MP4ToGIFStudio.spec 2>nul

echo [3/4] Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt

echo [4/4] Building EXE with PyInstaller...
pyinstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --onedir ^
  --name "MP4ToGIFStudio" ^
  --add-binary "tools\ffmpeg\ffmpeg.exe;tools\ffmpeg" ^
  --add-binary "tools\ffmpeg\ffprobe.exe;tools\ffmpeg" ^
  --hidden-import PySide6.QtMultimedia ^
  --hidden-import PySide6.QtMultimediaWidgets ^
  app.py

echo.
echo ========================================
echo  Build finished
echo ========================================
echo.
echo EXE location:
echo dist\MP4ToGIFStudio\MP4ToGIFStudio.exe
echo.
pause