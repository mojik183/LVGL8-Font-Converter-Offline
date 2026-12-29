@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo ERROR: Virtual environment not found.
  echo Run run_windows.bat once, or create .venv and install requirements.
  pause
  exit /b 1
)

call .venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install pyinstaller

REM main.py uses sibling-module imports (font_browser and converter).
REM Add app\ explicitly to PyInstaller's module search path so those modules
REM are bundled into the frozen application.
python -m PyInstaller --noconfirm --clean --windowed ^
  --name LVGLFontConverter ^
  --paths "%CD%\app" ^
  --hidden-import font_browser ^
  --hidden-import converter ^
  --add-data "engine;engine" ^
  app\main.py

if errorlevel 1 (
  echo.
  echo BUILD FAILED. Review the PyInstaller errors above.
  pause
  exit /b 1
)

echo.
echo Build finished successfully.
echo Run: dist\LVGLFontConverter\LVGLFontConverter.exe
echo Keep the complete dist\LVGLFontConverter folder together.
pause
