@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js was not found.
  echo Install Node.js once, then run this script again.
  echo For a fully offline deployment, place node.exe in the runtime folder.
  pause
  exit /b 1
)
echo Installing pinned lv_font_conv 1.5.3 into the local engine folder...
call npm install --prefix engine --no-audit --no-fund
if errorlevel 1 (
  echo Engine installation failed.
  pause
  exit /b 1
)
echo.
echo Engine installed. The converter can now run without network access.
echo Keep the engine folder with the application.
pause
