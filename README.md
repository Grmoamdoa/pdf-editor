# Free PDF Editor (Local, Self-Hosted)

This project is a free local PDF editor with:

- full-page text editor modal with drag character selection
- single-character to multi-line in-place replacement/delete
- per-page staged editing with undo/redo and explicit save/cancel
- page reordering
- page removal
- page append from another PDF
- download of edited output

## Tech stack

- FastAPI backend (`/app/main.py`)
- PyMuPDF for PDF manipulation
- Vanilla HTML/CSS/JS frontend (`/frontend`)

## Run

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start the app:

```bash
uvicorn app.main:app --reload
```

4. Open:

- http://127.0.0.1:8000

## Package As A Desktop App

This repo can now be packaged into a double-clickable desktop app that opens the editor in a native window instead of requiring Terminal.

### macOS build

1. Install packaging dependencies:

```bash
pip install -r requirements-packaging.txt
```

2. Build the app bundle:

```bash
./scripts/build_macos.sh
```

3. Open the packaged app:

- `dist/Free PDF Editor.app`

### Windows build

PyInstaller must build on the target OS, so the Windows package needs to be built on a Windows machine or Windows CI runner.

Use Python 3.13 on Windows for the build environment. `pywebview` depends on `pythonnet` there, and `pythonnet` currently supports Python 3.7-3.13, not Python 3.14.

1. Create a Windows build environment:

```bat
scripts\setup_windows_build_env.bat
```

2. Or, if you are setting it up manually, install packaging dependencies:

```bat
pip install -r requirements-packaging.txt
```

3. Build the Windows app:

```bat
scripts\build_windows.bat
```

4. Open the packaged app:

- `dist\Free PDF Editor\Free PDF Editor.exe`

If Windows shows an error like `Failed to load Python DLL ... python313.dll`, check these first:

- build with Python 3.13, not 3.14
- keep the entire `dist\Free PDF Editor` folder together; do not move only the `.exe`
- extract the full zip before running

The current Windows build is configured to avoid PyInstaller's nested `_internal` layout and disables UPX on Windows to reduce DLL load/startup issues on other machines.

### GitHub Actions build

If you want both platforms without manually switching machines, this repo now includes a workflow at `.github/workflows/build-desktop.yml` that builds:

- macOS artifact on `macos-14`
- Windows artifact on `windows-latest`

### Packaging notes

- The packaged app starts the FastAPI server locally on `127.0.0.1` and opens it inside a native desktop window via `pywebview`.
- In source/dev mode, session files still live under `/sessions` in this workspace.
- In the packaged app, session files move to the user's app data folder so the bundle stays read-only:
  - macOS: `~/Library/Application Support/FreePdfEditor/sessions`
  - Windows: `%APPDATA%/FreePdfEditor/sessions`
  - Linux: `$XDG_DATA_HOME/FreePdfEditor/sessions` or `~/.local/share/FreePdfEditor/sessions`
- On Windows, `pywebview` prefers the WebView2-based `edgechromium` renderer when WebView2 Runtime is available and falls back to `mshtml` otherwise.
- For wider sharing on macOS, code signing and notarization are still recommended so Gatekeeper warnings are reduced.
- For wider sharing on Windows, code signing is also recommended so SmartScreen warnings are reduced.

## Tests

Install dev dependencies and run:

```bash
pip install -r requirements-dev.txt
pytest -q
```

## Notes

- Text replacement in PDFs is format-sensitive. This app uses redaction + reinsertion with style matching and font-size fit reduction, which works well for many born-digital PDFs but may not perfectly match all original fonts/kerning.
- For PDF form fields (like many D&D sheets), the editor updates widget field values directly when selections are inside a text field, which avoids old/new text stacking. Form-field text is auto-fit by reducing font size when needed, including smaller fallback sizes for tight fields.
- If style override is enabled with an explicit font size, that size is treated as fixed for the replacement (auto-shrink is disabled until override font size is cleared/disabled).
- Session files are stored under `/sessions` in this workspace.
- The legacy bulk find/replace backend endpoint is still available, but the UI is hidden in the MVP while full-page editing is being validated.

## Hosting Note

- This repo is not currently set up for GitHub Pages as-is.
- GitHub Pages serves static files only, but this app depends on the FastAPI + PyMuPDF backend for PDF upload, preview rendering, editing, session storage, and download generation.
- The frontend also uses site-root paths such as `/app.js`, `/styles.css`, and `/api/...`, so even the static asset paths would need adjustment for most project-site GitHub Pages deployments.
- To share it with a simple link, either host the Python backend somewhere other than GitHub Pages or refactor the app so all PDF work happens in the browser.

## Project Status

Completed:

- browser-based local editor with page organize/append/download
- full-page text editing and image placement tools
- desktop packaging scaffolding for a macOS app bundle via `pywebview` + `PyInstaller`
- cross-platform packaging setup for macOS and Windows
- local macOS build verified with output at `dist/Free PDF Editor.app`
- Windows packaging now uses the older flat onedir layout and disables UPX to reduce `python313.dll` startup failures
- GitHub Pages feasibility was assessed, and the current architecture requires a backend so it is not ready for static-only hosting
- resume-style single-line text replacement now preserves original baselines when tight line bounding boxes overlap; smoke-tested with output at `output/pdf/sample_resume_edited.pdf`

Next:

- smoke-test the packaged `.app` on a clean machine
- build and smoke-test the Windows `.exe` on a Windows machine or CI runner
- smoke-test more dense single-line replacements, especially contact lines, skill lists, and narrow table cells
- add app icon plus code signing/notarization if you plan to distribute outside your own Mac
- if you want URL-based access, either deploy the FastAPI app on a server host or convert the PDF pipeline to fully client-side processing
