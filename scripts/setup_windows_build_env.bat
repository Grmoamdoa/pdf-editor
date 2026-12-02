@echo off
setlocal

set "ROOT_DIR=%~dp0.."
cd /d "%ROOT_DIR%"

where py >nul 2>nul
if errorlevel 1 (
  echo The Python launcher ^('py'^) was not found.
  echo Install Python 3.13 for Windows, then rerun this script.
  exit /b 1
)

py -3.13 -V >nul 2>nul
if errorlevel 1 (
  echo Python 3.13 was not found.
  echo Install Python 3.13, then rerun this script.
  exit /b 1
)

py -3.13 -m venv .venv
call .venv\Scripts\python.exe -m pip install --upgrade pip
call .venv\Scripts\python.exe -m pip install -r requirements-packaging.txt

echo.
echo Windows build environment is ready.
echo Next step: scripts\build_windows.bat
