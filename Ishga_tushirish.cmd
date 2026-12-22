@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PATH=%CD%\bin;%PATH%"
set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  uv venv --python 3.11 .venv
  if errorlevel 1 goto fail
)
if /I "%PY%"=="%CD%\.venv\Scripts\python.exe" (
  uv pip install --python "%PY%" -r requirements.txt
  if errorlevel 1 goto fail
)
where node >nul 2>&1 || echo YouTube uchun Node.js o'rnating.
where ffmpeg >nul 2>&1 || goto media
where ffprobe >nul 2>&1 || goto media
"%PY%" -X utf8 -B install_models.py --quick
if errorlevel 1 goto fail
"%PY%" -X utf8 -u app.py
if errorlevel 1 goto fail
exit /b 0
:media
echo FFmpeg va FFprobe kerak. YORIQNOMA.md faylini o'qing.
:fail
pause
exit /b 1
