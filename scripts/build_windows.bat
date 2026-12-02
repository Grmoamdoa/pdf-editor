@echo off
setlocal

set "ROOT_DIR=%~dp0.."
if exist "%ROOT_DIR%\.venv\Scripts\python.exe" (
  set "PYTHON_BIN=%ROOT_DIR%\.venv\Scripts\python.exe"
) else if defined PYTHON_BIN (
  set "PYTHON_BIN=%PYTHON_BIN%"
) else (
  set "PYTHON_BIN=python"
)

cd /d "%ROOT_DIR%"
"%PYTHON_BIN%" -m PyInstaller pdf_editor.spec --noconfirm --clean
