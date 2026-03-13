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
