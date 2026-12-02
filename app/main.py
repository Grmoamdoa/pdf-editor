from __future__ import annotations

import os
import re
import shutil
import sys
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import fitz
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

APP_DISPLAY_NAME = "Free PDF Editor"
ROOT = Path(__file__).resolve().parent.parent


def _bundle_root() -> Path:
    if getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS)
    return ROOT


def _default_user_data_root() -> Path:
    override = os.getenv("PDF_EDITOR_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()

    if sys.platform == "darwin":
        return (Path.home() / "Library" / "Application Support" / "FreePdfEditor").resolve()
    if sys.platform.startswith("win"):
        appdata = os.getenv("APPDATA")
        if appdata:
            return (Path(appdata) / "FreePdfEditor").resolve()
        return (Path.home() / "AppData" / "Roaming" / "FreePdfEditor").resolve()

    xdg_data_home = os.getenv("XDG_DATA_HOME")
    if xdg_data_home:
        return (Path(xdg_data_home) / "FreePdfEditor").resolve()
    return (Path.home() / ".local" / "share" / "FreePdfEditor").resolve()


def _is_packaged_runtime() -> bool:
    return bool(getattr(sys, "frozen", False) or getattr(sys, "_MEIPASS", None))


BUNDLE_ROOT = _bundle_root()
STATIC_DIR = Path(os.getenv("PDF_EDITOR_STATIC_DIR") or (BUNDLE_ROOT / "frontend")).resolve()
SESSION_ROOT = ROOT / "sessions"
if _is_packaged_runtime():
    SESSION_ROOT = (_default_user_data_root() / "sessions").resolve()
SESSION_ROOT.mkdir(parents=True, exist_ok=True)

MAX_UPLOAD_SIZE_BYTES = 100 * 1024 * 1024
ALLOWED_CONTENT_TYPES = {"application/pdf", "application/x-pdf", "binary/octet-stream"}
MAX_EDITOR_HISTORY = 30
EDITOR_MIN_FONT_SIZE = 6.0
EDITOR_WIDGET_MIN_FONT_SIZE = 3.5
EDITOR_WIDGET_SAFE_LEFTOVER_MIN = 0.5
EDITOR_WIDGET_SINGLELINE_SAFE_WIDTH_PAD = 0.5
MAX_IMAGE_UPLOAD_BYTES = 20 * 1024 * 1024
EDITOR_MIN_IMAGE_SIDE_PT = 4.0
EDITOR_MAX_IMAGE_DIM_PX = 12000
SUPPORTED_FALLBACK_FONT_NAMES = sorted(
    {str(name) for name in getattr(fitz, "Base14_fontdict", {}).keys()},
    key=lambda name: name.casefold(),
)

app = FastAPI(title="Free PDF Editor", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class SessionInfo(BaseModel):
    session_id: str
    filename: str
    page_count: int


class RenameSessionRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)


class ReplaceTextRequest(BaseModel):
    find_text: str = Field(min_length=1, max_length=2000)
    replace_text: str = Field(max_length=2000)
    case_sensitive: bool = False
    start_page_index: int | None = Field(default=None, ge=0)
    start_x_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    start_y_ratio: float | None = Field(default=None, ge=0.0, le=1.0)


class ReplaceTextResponse(BaseModel):
    replacements: int
    page_count: int


class OrganizeRequest(BaseModel):
    order: list[int] = Field(
        description="Final page order as 0-based indices into the current document pages."
    )


class AppendRequest(BaseModel):
    source_session_id: str = Field(min_length=1)


class EditorStyle(BaseModel):
    font_name: str | None = None
    font_size: float | None = Field(default=None, gt=0, le=512)
    color_rgb: tuple[float, float, float] | None = None

    @field_validator("color_rgb")
    @classmethod
    def validate_color_rgb(
        cls, value: tuple[float, float, float] | None
    ) -> tuple[float, float, float] | None:
        if value is None:
            return value
        if len(value) != 3:
            raise ValueError("color_rgb must be an RGB tuple.")
        for component in value:
            if component < 0 or component > 1:
                raise ValueError("color_rgb components must be between 0 and 1.")
        return value


class EditorFitOptions(BaseModel):
    mode: Literal["font_size_first", "spacing_then_font"] = "font_size_first"
    min_line_height: float = Field(default=0.75, ge=0.5, le=1.0)
    line_height_step: float = Field(default=0.05, gt=0.0, le=0.5)


class EditorBoundaryBox(BaseModel):
    x0: float | None = Field(default=None, ge=0.0, le=20000.0)
    y0: float | None = Field(default=None, ge=0.0, le=20000.0)
    x1: float | None = Field(default=None, ge=0.0, le=20000.0)
    y1: float | None = Field(default=None, ge=0.0, le=20000.0)
    pad_left: float = Field(default=0.0, ge=-500.0, le=500.0)
    pad_top: float = Field(default=0.0, ge=-500.0, le=500.0)
    pad_right: float = Field(default=0.0, ge=-500.0, le=500.0)
    pad_bottom: float = Field(default=0.0, ge=-500.0, le=500.0)


class EditorChar(BaseModel):
    char_id: str
    text: str
    bbox: tuple[float, float, float, float]
    origin: tuple[float, float] | None = None
    font_name: str
    font_size: float
    color_rgb: tuple[float, float, float]


class EditorModelResponse(BaseModel):
    session_id: str
    page_index: int
    page_count: int
    revision: int
    page_width: float
    page_height: float
    preview_url: str
    chars: list[EditorChar]
    default_style: EditorStyle
    supported_fallback_fonts: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ApplyEditRequest(BaseModel):
    revision: int = Field(ge=0)
    start_char_id: str = Field(min_length=1)
    end_char_id: str = Field(min_length=1)
    replacement_text: str = Field(default="", max_length=20000)
    style_override: EditorStyle | None = None
    fit_options: EditorFitOptions | None = None
    boundary_box: EditorBoundaryBox | None = None


class WhiteoutRequest(BaseModel):
    revision: int = Field(ge=0)
    x0: float = Field(ge=0.0, le=20000.0)
    y0: float = Field(ge=0.0, le=20000.0)
    x1: float = Field(ge=0.0, le=20000.0)
    y1: float = Field(ge=0.0, le=20000.0)


class RevisionResponse(BaseModel):
    revision: int
    warnings: list[str] = Field(default_factory=list)


@dataclass
class EditorDraft:
    session_id: str
    page_index: int
    draft_pdf_path: Path
    revision: int = 0
    undo_stack: list[Path] = field(default_factory=list)
    redo_stack: list[Path] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


EDITOR_DRAFTS: dict[str, EditorDraft] = {}


def _session_dir(session_id: str) -> Path:
    return SESSION_ROOT / session_id


def _session_pdf(session_id: str) -> Path:
    return _session_dir(session_id) / "document.pdf"


def _session_filename(session_id: str) -> Path:
    return _session_dir(session_id) / "filename.txt"


def _editor_key(session_id: str, page_index: int) -> str:
    return f"{session_id}:{page_index}"


def _editor_dir(session_id: str, page_index: int) -> Path:
    return _session_dir(session_id) / "editor" / f"page_{page_index}"


def _editor_snapshot_dir(session_id: str, page_index: int) -> Path:
    return _editor_dir(session_id, page_index) / "snapshots"


def _validate_session(session_id: str) -> Path:
    pdf_path = _session_pdf(session_id)
    if not pdf_path.exists():
        raise HTTPException(status_code=404, detail="Session not found.")
    return pdf_path


def _read_original_name(session_id: str) -> str:
    file_path = _session_filename(session_id)
    if not file_path.exists():
        return "edited.pdf"
    return file_path.read_text(encoding="utf-8").strip() or "edited.pdf"


def _normalize_pdf_name(filename: str) -> str:
    clean = Path(filename).name or "document.pdf"
    if not clean.lower().endswith(".pdf"):
        clean = f"{clean}.pdf"
    return clean


async def _read_upload_bytes(request: Request) -> bytes:
    content = await request.body()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File too large (max 100MB).")
    return content


def _extract_multipart_boundary(content_type: str) -> str | None:
    match = re.search(r'boundary=(?:"([^"]+)"|([^;]+))', content_type or "", flags=re.IGNORECASE)
    if not match:
        return None
    boundary = (match.group(1) or match.group(2) or "").strip()
    return boundary or None


def _parse_multipart_form_data(
    body: bytes, boundary: str
) -> tuple[dict[str, str], dict[str, tuple[str, bytes, str | None]]]:
    if not boundary:
        raise HTTPException(status_code=400, detail="Missing multipart boundary.")
    delimiter = f"--{boundary}".encode("utf-8")
    if delimiter not in body:
        raise HTTPException(status_code=400, detail="Invalid multipart payload.")

    fields: dict[str, str] = {}
    files: dict[str, tuple[str, bytes, str | None]] = {}
    parts = body.split(delimiter)
    for raw_part in parts[1:]:
        if raw_part.startswith(b"--"):
            break
        part = raw_part
        if part.startswith(b"\r\n"):
            part = part[2:]
        if part.endswith(b"\r\n"):
            part = part[:-2]
        if not part:
            continue

        headers_blob, sep, content = part.partition(b"\r\n\r\n")
        if not sep:
            continue

        headers: dict[str, str] = {}
        for line in headers_blob.decode("utf-8", errors="replace").split("\r\n"):
            if ":" not in line:
                continue
            key, value = line.split(":", 1)
            headers[key.strip().lower()] = value.strip()

        disposition = headers.get("content-disposition", "")
        name_match = re.search(r'name="([^"]+)"', disposition)
        if not name_match:
            continue
        field_name = name_match.group(1)
        filename_match = re.search(r'filename="([^"]*)"', disposition)
        if filename_match and filename_match.group(1):
            files[field_name] = (
                filename_match.group(1),
                content,
                headers.get("content-type"),
            )
            continue
        fields[field_name] = content.decode("utf-8", errors="replace")

    return fields, files


def _parse_bool_form_field(value: str | None, *, default: bool, field_name: str) -> bool:
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise HTTPException(status_code=400, detail=f"Invalid boolean value for {field_name}.")


def _open_pdf_or_400(pdf_path: Path) -> fitz.Document:
    try:
        return fitz.open(pdf_path)
    except Exception as exc:  # pragma: no cover - library exception details vary
        raise HTTPException(status_code=400, detail="Invalid or corrupted PDF.") from exc


def _save_overwrite(doc: fitz.Document, pdf_path: Path) -> None:
    temp_path = pdf_path.with_suffix(".tmp.pdf")
    if temp_path.exists():
        temp_path.unlink()
    doc.save(temp_path, garbage=3, deflate=True)
    os.replace(temp_path, pdf_path)


def _cleanup_paths(paths: list[Path]) -> None:
    while paths:
        path = paths.pop()
        if path.exists():
            path.unlink()


def _cleanup_draft(session_id: str, page_index: int) -> None:
    key = _editor_key(session_id, page_index)
    draft = EDITOR_DRAFTS.pop(key, None)
    if draft:
        _cleanup_paths(draft.undo_stack)
        _cleanup_paths(draft.redo_stack)
    editor_path = _editor_dir(session_id, page_index)
    if editor_path.exists():
        shutil.rmtree(editor_path, ignore_errors=True)


def _require_draft(session_id: str, page_index: int) -> EditorDraft:
    draft = EDITOR_DRAFTS.get(_editor_key(session_id, page_index))
    if not draft or not draft.draft_pdf_path.exists():
        raise HTTPException(status_code=404, detail="Editor draft not found. Start editor first.")
    return draft


def _snapshot_current_pdf(draft: EditorDraft, stack: list[Path], prefix: str) -> Path:
    snapshot_dir = _editor_snapshot_dir(draft.session_id, draft.page_index)
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot_path = snapshot_dir / f"{prefix}_{uuid.uuid4().hex}.pdf"
    shutil.copyfile(draft.draft_pdf_path, snapshot_path)
    stack.append(snapshot_path)
    while len(stack) > MAX_EDITOR_HISTORY:
        old_path = stack.pop(0)
        if old_path.exists():
            old_path.unlink()
    return snapshot_path


def _is_rect_after_anchor(
    *,
    page_index: int,
    page: fitz.Page,
    rect: fitz.Rect,
    start_page_index: int | None,
    start_x_ratio: float | None,
    start_y_ratio: float | None,
) -> bool:
    if start_page_index is None:
        return True
    if page_index < start_page_index:
        return False
    if page_index > start_page_index:
        return True
    if start_x_ratio is None or start_y_ratio is None:
        return True

    width = max(page.rect.width, 1.0)
    height = max(page.rect.height, 1.0)
    rect_x = max(0.0, min(1.0, rect.x0 / width))
    rect_y = max(0.0, min(1.0, rect.y0 / height))
    epsilon = 1e-5
    if rect_y > start_y_ratio + epsilon:
        return True
    if abs(rect_y - start_y_ratio) <= epsilon and rect_x + epsilon >= start_x_ratio:
        return True
    return False


def _color_int_to_rgb01(color_int: int | None) -> tuple[float, float, float]:
    try:
        r, g, b = fitz.sRGB_to_rgb(int(color_int or 0))
    except Exception:
        return (0.0, 0.0, 0.0)
    return (r / 255.0, g / 255.0, b / 255.0)


def _clamp_rgb01(rgb: tuple[float, ...] | list[float] | float | int | None) -> tuple[float, float, float]:
    if rgb is None:
        return (0.0, 0.0, 0.0)

    values: tuple[float, ...]
    if isinstance(rgb, (int, float)):
        values = (float(rgb),)
    else:
        try:
            values = tuple(float(v) for v in rgb)
        except Exception:
            return (0.0, 0.0, 0.0)

    if not values:
        return (0.0, 0.0, 0.0)
    if len(values) == 1:
        gray = max(0.0, min(1.0, values[0]))
        return (gray, gray, gray)
    if len(values) < 3:
        return (0.0, 0.0, 0.0)

    return (
        max(0.0, min(1.0, values[0])),
        max(0.0, min(1.0, values[1])),
        max(0.0, min(1.0, values[2])),
    )


def _validate_editor_image_payload(image_bytes: bytes) -> None:
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image is empty.")
    if len(image_bytes) > MAX_IMAGE_UPLOAD_BYTES:
        raise HTTPException(status_code=400, detail="Image file is too large (max 20MB).")

    try:
        pixmap = fitz.Pixmap(image_bytes)
    except Exception as exc:  # pragma: no cover - library exception details vary
        raise HTTPException(status_code=400, detail="Uploaded image is invalid or unsupported.") from exc

    width = int(getattr(pixmap, "width", 0) or 0)
    height = int(getattr(pixmap, "height", 0) or 0)
    if width <= 0 or height <= 0:
        raise HTTPException(status_code=400, detail="Uploaded image has invalid dimensions.")
    if width > EDITOR_MAX_IMAGE_DIM_PX or height > EDITOR_MAX_IMAGE_DIM_PX:
        raise HTTPException(
            status_code=400,
            detail=f"Image dimensions exceed limit ({EDITOR_MAX_IMAGE_DIM_PX}px max per side).",
        )


def _normalize_image_rect_to_page(
    *,
    page_rect: fitz.Rect,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
) -> fitz.Rect:
    left = min(float(x0), float(x1))
    top = min(float(y0), float(y1))
    right = max(float(x0), float(x1))
    bottom = max(float(y0), float(y1))
    normalized = fitz.Rect(left, top, right, bottom) & page_rect
    return normalized


def _page_has_annots(page: fitz.Page) -> bool:
    return page.first_annot is not None


def _page_has_widgets(page: fitz.Page) -> bool:
    widgets = page.widgets() or []
    return any(True for _ in widgets)


def _rects_overlap(a: fitz.Rect, b: fitz.Rect) -> bool:
    overlap = fitz.Rect(a) & fitz.Rect(b)
    return overlap.width > 0 and overlap.height > 0


def _remove_overlapping_button_widgets(page: fitz.Page, target_rect: fitz.Rect) -> tuple[int, int]:
    removed_buttons = 0
    preserved_overlaps = 0
    for widget in list(page.widgets() or []):
        try:
            widget_rect = fitz.Rect(widget.rect).normalize()
        except Exception:
            continue
        if not _rects_overlap(widget_rect, target_rect):
            continue

        field_type = int(getattr(widget, "field_type", fitz.PDF_WIDGET_TYPE_UNKNOWN) or 0)
        if field_type == fitz.PDF_WIDGET_TYPE_BUTTON:
            page.delete_widget(widget)
            removed_buttons += 1
        else:
            preserved_overlaps += 1

    return removed_buttons, preserved_overlaps


def _extract_editor_chars(page: fitz.Page) -> tuple[list[EditorChar], EditorStyle]:
    raw = page.get_text("rawdict")
    chars: list[EditorChar] = []
    style_counter: Counter[tuple[str, float, tuple[float, float, float]]] = Counter()

    blocks = raw.get("blocks", [])
    for block_index, block in enumerate(blocks):
        if block.get("type") != 0:
            continue
        for line_index, line in enumerate(block.get("lines", [])):
            for span_index, span in enumerate(line.get("spans", [])):
                font_name = str(span.get("font") or "helv")
                font_size = float(span.get("size") or 12.0)
                color_rgb = _color_int_to_rgb01(span.get("color"))
                span_chars = span.get("chars", [])
                if span_chars:
                    style_counter[(font_name, round(font_size, 2), color_rgb)] += len(span_chars)

                for char_index, char in enumerate(span_chars):
                    text = str(char.get("c", ""))
                    bbox = char.get("bbox")
                    if not text or not bbox or len(bbox) != 4:
                        continue
                    x0, y0, x1, y1 = (float(v) for v in bbox)
                    raw_origin = char.get("origin")
                    origin = None
                    if raw_origin and len(raw_origin) == 2:
                        origin = (float(raw_origin[0]), float(raw_origin[1]))
                    chars.append(
                        EditorChar(
                            char_id=f"{block_index}:{line_index}:{span_index}:{char_index}",
                            text=text,
                            bbox=(x0, y0, x1, y1),
                            origin=origin,
                            font_name=font_name,
                            font_size=font_size,
                            color_rgb=color_rgb,
                        )
                    )

    if style_counter:
        font_name, font_size, color_rgb = style_counter.most_common(1)[0][0]
        default_style = EditorStyle(
            font_name=font_name,
            font_size=font_size,
            color_rgb=color_rgb,
        )
    elif chars:
        first = chars[0]
        default_style = EditorStyle(
            font_name=first.font_name,
            font_size=first.font_size,
            color_rgb=first.color_rgb,
        )
    else:
        default_style = EditorStyle(font_name="helv", font_size=12.0, color_rgb=(0.0, 0.0, 0.0))
    return chars, default_style


def _resolve_char_range(chars: list[EditorChar], start_char_id: str, end_char_id: str) -> tuple[int, int]:
    index_by_id = {char.char_id: idx for idx, char in enumerate(chars)}
    if start_char_id not in index_by_id:
        raise HTTPException(status_code=400, detail="start_char_id not found on page.")
    if end_char_id not in index_by_id:
        raise HTTPException(status_code=400, detail="end_char_id not found on page.")
    start_index = index_by_id[start_char_id]
    end_index = index_by_id[end_char_id]
    if start_index > end_index:
        start_index, end_index = end_index, start_index
    return start_index, end_index


def _dominant_style(chars: list[EditorChar], fallback: EditorStyle) -> EditorStyle:
    if not chars:
        return fallback
    style_counter: Counter[tuple[str, float, tuple[float, float, float]]] = Counter()
    for char in chars:
        style_counter[
            (
                char.font_name,
                round(char.font_size, 2),
                _clamp_rgb01(char.color_rgb),
            )
        ] += 1
    font_name, font_size, color_rgb = style_counter.most_common(1)[0][0]
    return EditorStyle(font_name=font_name, font_size=font_size, color_rgb=color_rgb)


def _merge_styles(base: EditorStyle, override: EditorStyle | None) -> EditorStyle:
    if not override:
        return base
    return EditorStyle(
        font_name=(override.font_name.strip() if override.font_name else base.font_name),
        font_size=(override.font_size if override.font_size is not None else base.font_size),
        color_rgb=(override.color_rgb if override.color_rgb is not None else base.color_rgb),
    )


def _probe_textbox_leftover(
    *,
    page_width: float,
    page_height: float,
    rect: fitz.Rect,
    text: str,
    font_size: float,
    font_name: str,
    color_rgb: tuple[float, float, float],
    line_height: float | None = None,
) -> float:
    probe_doc = fitz.open()
    probe_page = probe_doc.new_page(width=page_width, height=page_height)
    kwargs: dict[str, object] = {
        "fontsize": font_size,
        "fontname": font_name,
        "color": color_rgb,
        "align": fitz.TEXT_ALIGN_LEFT,
    }
    if line_height is not None:
        kwargs["lineheight"] = line_height
    leftover = probe_page.insert_textbox(rect, text, **kwargs)
    probe_doc.close()
    return float(leftover)


def _selected_chars_are_single_line(chars: list[EditorChar]) -> bool:
    if not chars:
        return False
    first_parts = chars[0].char_id.split(":")
    if len(first_parts) < 2:
        return False
    first_line_key = tuple(first_parts[:2])
    for char in chars:
        parts = char.char_id.split(":")
        if len(parts) < 2 or tuple(parts[:2]) != first_line_key:
            return False
    return True


def _text_width_leftover(text: str, *, rect: fitz.Rect, font_name: str, font_size: float) -> float:
    return float(rect.width) - float(fitz.get_text_length(text, fontname=font_name, fontsize=font_size))


def _probe_widget_text_fit(
    *,
    page_width: float,
    page_height: float,
    rect: fitz.Rect,
    text: str,
    font_size: float,
    font_name: str,
    color_rgb: tuple[float, float, float],
    field_flags: int,
) -> float:
    flags = int(field_flags or 0)
    is_multiline = bool(flags & fitz.PDF_TX_FIELD_IS_MULTILINE)
    is_comb = bool(flags & getattr(fitz, "PDF_TX_FIELD_IS_COMB", 0))
    has_line_breaks = ("\n" in text) or ("\r" in text)

    if not is_multiline and not is_comb and not has_line_breaks:
        available_width = max(float(rect.width) - EDITOR_WIDGET_SINGLELINE_SAFE_WIDTH_PAD, 0.0)
        text_width = float(fitz.get_text_length(text, fontname=font_name, fontsize=font_size))
        return available_width - text_width

    return _probe_textbox_leftover(
        page_width=page_width,
        page_height=page_height,
        rect=rect,
        text=text,
        font_size=font_size,
        font_name=font_name,
        color_rgb=color_rgb,
    )


def _rect_intersects_char(rect: fitz.Rect, char: EditorChar) -> bool:
    return not (rect & fitz.Rect(*char.bbox)).is_empty


def _rect_meaningfully_overlaps_char(
    rect: fitz.Rect,
    char: EditorChar,
    *,
    min_overlap_area: float = 0.2,
    min_char_overlap_ratio: float = 0.15,
) -> bool:
    overlap = rect & fitz.Rect(*char.bbox)
    if overlap.is_empty:
        return False
    overlap_area = float(overlap.get_area())
    if overlap_area < min_overlap_area:
        return False
    char_area = max(float(fitz.Rect(*char.bbox).get_area()), 1e-6)
    return (overlap_area / char_area) >= min_char_overlap_ratio


def _is_probable_duplicate_selected_char(
    candidate: EditorChar,
    selected_chars: list[EditorChar],
    *,
    center_tolerance: float = 0.8,
) -> bool:
    candidate_text = candidate.text
    if not candidate_text:
        return False
    candidate_cx = (candidate.bbox[0] + candidate.bbox[2]) / 2.0
    candidate_cy = (candidate.bbox[1] + candidate.bbox[3]) / 2.0
    for selected in selected_chars:
        if selected.text != candidate_text:
            continue
        selected_cx = (selected.bbox[0] + selected.bbox[2]) / 2.0
        selected_cy = (selected.bbox[1] + selected.bbox[3]) / 2.0
        if (
            abs(candidate_cx - selected_cx) <= center_tolerance
            and abs(candidate_cy - selected_cy) <= center_tolerance
        ):
            return True
    return False


def _intersects_all_selected(rect: fitz.Rect, selected_chars: list[EditorChar]) -> bool:
    return all(_rect_intersects_char(rect, char) for char in selected_chars)


def _tighten_selection_rect_against_unselected_chars(
    *,
    selection_rect: fitz.Rect,
    selected_chars: list[EditorChar],
    all_chars: list[EditorChar],
    page_rect: fitz.Rect,
) -> fitz.Rect:
    if not selected_chars:
        return selection_rect

    selected_ids = {char.char_id for char in selected_chars}
    selected_min_x = min(char.bbox[0] for char in selected_chars)
    selected_max_x = max(char.bbox[2] for char in selected_chars)
    selected_min_y = min(char.bbox[1] for char in selected_chars)
    selected_max_y = max(char.bbox[3] for char in selected_chars)
    selected_mid_x = (selected_min_x + selected_max_x) / 2.0
    selected_mid_y = (selected_min_y + selected_max_y) / 2.0
    selected_width = max(selected_max_x - selected_min_x, 0.1)
    selected_height = max(selected_max_y - selected_min_y, 0.1)
    line_gap_threshold = max(0.75, selected_height * 0.35)
    min_width = max(0.2, selected_width * 0.65)
    min_height = max(0.2, selected_height * 0.58)

    overlaps = [
        char
        for char in all_chars
        if char.char_id not in selected_ids and _rect_intersects_char(selection_rect, char)
    ]
    if not overlaps:
        return selection_rect

    below_tops = [
        char.bbox[1]
        for char in overlaps
        if ((char.bbox[1] + char.bbox[3]) / 2.0) > (selected_mid_y + line_gap_threshold)
    ]
    above_bottoms = [
        char.bbox[3]
        for char in overlaps
        if ((char.bbox[1] + char.bbox[3]) / 2.0) < (selected_mid_y - line_gap_threshold)
    ]
    right_lefts = [char.bbox[0] for char in overlaps if ((char.bbox[0] + char.bbox[2]) / 2.0) >= selected_mid_x]
    left_rights = [char.bbox[2] for char in overlaps if ((char.bbox[0] + char.bbox[2]) / 2.0) < selected_mid_x]

    margin = 0.05
    tightened = fitz.Rect(selection_rect)
    adjustments: list[tuple[str, float]] = []

    if below_tops:
        adjustments.append(("y1", min(below_tops) - margin))
    if above_bottoms:
        adjustments.append(("y0", max(above_bottoms) + margin))
    if right_lefts:
        adjustments.append(("x1", min(right_lefts) - margin))
    if left_rights:
        adjustments.append(("x0", max(left_rights) + margin))

    for axis, value in adjustments:
        trial = fitz.Rect(tightened)
        setattr(trial, axis, value)
        trial = trial & page_rect
        if trial.width < min_width or trial.height < min_height:
            continue
        if not _intersects_all_selected(trial, selected_chars):
            continue
        tightened = trial

    return tightened


def _apply_boundary_padding(selection_rect: fitz.Rect, boundary_box: EditorBoundaryBox, page_rect: fitz.Rect) -> fitz.Rect:
    has_exact_box = all(
        value is not None for value in (boundary_box.x0, boundary_box.y0, boundary_box.x1, boundary_box.y1)
    )
    if has_exact_box:
        x0 = min(float(boundary_box.x0), float(boundary_box.x1))
        y0 = min(float(boundary_box.y0), float(boundary_box.y1))
        x1 = max(float(boundary_box.x0), float(boundary_box.x1))
        y1 = max(float(boundary_box.y0), float(boundary_box.y1))
        return fitz.Rect(x0, y0, x1, y1) & page_rect

    expanded = fitz.Rect(
        selection_rect.x0 - boundary_box.pad_left,
        selection_rect.y0 - boundary_box.pad_top,
        selection_rect.x1 + boundary_box.pad_right,
        selection_rect.y1 + boundary_box.pad_bottom,
    )
    return expanded & page_rect


def _line_height_candidates(*, min_line_height: float, step: float) -> list[float | None]:
    candidates: list[float | None] = [None]
    current = 1.0
    seen: set[float] = set()
    while current >= min_line_height - 1e-9:
        rounded = round(current, 3)
        if rounded not in seen:
            seen.add(rounded)
            candidates.append(rounded)
        current -= step
    min_rounded = round(min_line_height, 3)
    if min_rounded not in seen:
        candidates.append(min_rounded)
    return candidates


def _required_widget_leftover(font_size: float, *, field_flags: int) -> float:
    if not (int(field_flags or 0) & fitz.PDF_TX_FIELD_IS_MULTILINE):
        return 0.0
    # A small fixed buffer avoids edge-clipping in tight multiline widgets without
    # forcing unnecessary downscaling on larger fields.
    return EDITOR_WIDGET_SAFE_LEFTOVER_MIN


def _replace_first_relaxed(source: str, target: str, replacement: str) -> tuple[str, bool]:
    if not target:
        return source, False

    direct_index = source.find(target)
    if direct_index >= 0:
        return (
            source[:direct_index] + replacement + source[direct_index + len(target) :],
            True,
        )

    trimmed = target.strip()
    if not trimmed:
        return source, False
    tokens = [token for token in re.split(r"\s+", trimmed) if token]
    if not tokens:
        return source, False

    pattern = r"\s+".join(re.escape(token) for token in tokens)
    match = re.search(pattern, source, flags=re.DOTALL)
    if not match:
        return source, False
    return source[: match.start()] + replacement + source[match.end() :], True


def _select_text_widget_for_selection(
    page: fitz.Page, selected_chars: list[EditorChar], selection_rect: fitz.Rect
) -> fitz.Widget | None:
    best_widget: fitz.Widget | None = None
    best_score = -1.0
    best_inside_ratio = 0.0
    selection_area = max(selection_rect.get_area(), 1.0)
    for widget in page.widgets() or []:
        if widget.field_type != fitz.PDF_WIDGET_TYPE_TEXT:
            continue
        overlap = selection_rect & widget.rect
        if overlap.is_empty or overlap.get_area() <= 0:
            continue

        inside_count = 0
        for char in selected_chars:
            cx = (char.bbox[0] + char.bbox[2]) / 2.0
            cy = (char.bbox[1] + char.bbox[3]) / 2.0
            if widget.rect.contains(fitz.Point(cx, cy)):
                inside_count += 1
        inside_ratio = inside_count / max(len(selected_chars), 1)
        overlap_ratio = overlap.get_area() / selection_area
        score = (0.65 * overlap_ratio) + (0.35 * inside_ratio)

        if score > best_score:
            best_score = score
            best_inside_ratio = inside_ratio
            best_widget = widget

    if not best_widget:
        return None
    if best_inside_ratio < 0.7:
        return None
    return best_widget


def _apply_widget_edit_if_possible(
    *,
    page: fitz.Page,
    selected_chars: list[EditorChar],
    selection_rect: fitz.Rect,
    replacement_text: str,
    style_override: EditorStyle | None,
) -> tuple[bool, list[str]]:
    widget = _select_text_widget_for_selection(page, selected_chars, selection_rect)
    if not widget:
        return False, []

    warnings: list[str] = []
    selected_text = "".join(char.text for char in selected_chars)
    current_value = str(widget.field_value or "")
    new_value, replaced = _replace_first_relaxed(current_value, selected_text, replacement_text)

    if not replaced:
        selected_compact = "".join(selected_text.split())
        current_compact = "".join(current_value.split())
        if selected_compact and selected_compact == current_compact:
            new_value = replacement_text
            replaced = True

    if not replaced:
        raise HTTPException(
            status_code=400,
            detail=(
                "Selection overlaps a PDF form field but could not be mapped to a replaceable segment. "
                "Try selecting only text inside that field, or select the full field content."
            ),
        )

    base_font_name = str(getattr(widget, "text_font", "") or "Helv")
    user_fallback_font = (
        style_override.font_name.strip()
        if style_override and style_override.font_name and style_override.font_name.strip()
        else None
    )
    chosen_font = base_font_name
    chosen_color = _clamp_rgb01(
        style_override.color_rgb
        if style_override and style_override.color_rgb is not None
        else tuple(getattr(widget, "text_color", (0.0, 0.0, 0.0)) or (0.0, 0.0, 0.0))
    )
    field_flags = int(getattr(widget, "field_flags", 0) or 0)
    is_multiline_widget = bool(field_flags & fitz.PDF_TX_FIELD_IS_MULTILINE)
    fixed_size_override = bool(style_override and style_override.font_size is not None and not is_multiline_widget)

    inferred_size = max(
        [char.font_size for char in selected_chars if char.font_size > 0] or [12.0]
    )
    widget_font_size = float(getattr(widget, "text_fontsize", 0) or 0)
    start_size = (
        float(style_override.font_size)
        if style_override and style_override.font_size is not None
        else (widget_font_size if widget_font_size > 0 else inferred_size)
    )
    if fixed_size_override:
        start_size = max(start_size, 0.1)
    else:
        start_size = max(start_size, EDITOR_WIDGET_MIN_FONT_SIZE)

    border_pad = max(0.5, float(getattr(widget, "border_width", 1) or 1))
    inner_rect = fitz.Rect(
        widget.rect.x0 + border_pad,
        widget.rect.y0 + border_pad,
        widget.rect.x1 - border_pad,
        widget.rect.y1 - border_pad,
    )
    if inner_rect.width < 2 or inner_rect.height < 2:
        inner_rect = fitz.Rect(widget.rect)

    page_width = float(page.rect.width)
    page_height = float(page.rect.height)

    def _advance_widget_font_fallback() -> bool:
        nonlocal chosen_font
        current_key = chosen_font.casefold()
        if user_fallback_font and user_fallback_font.casefold() != current_key:
            chosen_font = user_fallback_font
            warnings.append("Original form-field font could not be used. Applied requested fallback font.")
            return True
        if current_key != "helv":
            chosen_font = "Helv"
            if user_fallback_font and current_key == user_fallback_font.casefold():
                warnings.append("Requested fallback form-field font could not be used. Applied Helvetica fallback.")
            else:
                warnings.append("Original form-field font could not be used. Applied Helvetica fallback.")
            return True
        return False

    # Validate font support and fallback if needed.
    if new_value:
        while True:
            try:
                _probe_widget_text_fit(
                    page_width=page_width,
                    page_height=page_height,
                    rect=inner_rect,
                    text=new_value,
                    font_size=start_size,
                    font_name=chosen_font,
                    color_rgb=chosen_color,
                    field_flags=field_flags,
                )
                break
            except Exception:
                if not _advance_widget_font_fallback():
                    break

    applied_size = start_size
    if new_value:
        if fixed_size_override:
            while True:
                try:
                    leftover = _probe_widget_text_fit(
                        page_width=page_width,
                        page_height=page_height,
                        rect=inner_rect,
                        text=new_value,
                        font_size=applied_size,
                        font_name=chosen_font,
                        color_rgb=chosen_color,
                        field_flags=field_flags,
                    )
                    break
                except Exception as exc:
                    if _advance_widget_font_fallback():
                        continue
                    raise HTTPException(
                        status_code=400, detail="Failed to render replacement text in the form field."
                    ) from exc
            if leftover < 0:
                warnings.append(
                    f"Form field text overflowed at fixed override font size {applied_size:.1f}pt."
                )
        else:
            fits = False
            trial_size = start_size
            leftover = -1.0
            while trial_size >= EDITOR_WIDGET_MIN_FONT_SIZE - 1e-9:
                try:
                    leftover = _probe_widget_text_fit(
                        page_width=page_width,
                        page_height=page_height,
                        rect=inner_rect,
                        text=new_value,
                        font_size=trial_size,
                        font_name=chosen_font,
                        color_rgb=chosen_color,
                        field_flags=field_flags,
                    )
                except Exception as exc:
                    if _advance_widget_font_fallback():
                        continue
                    raise HTTPException(
                        status_code=400, detail="Failed to size replacement text for the form field."
                    ) from exc

                required_leftover = _required_widget_leftover(trial_size, field_flags=field_flags)
                if leftover >= required_leftover:
                    fits = True
                    applied_size = trial_size
                    break
                trial_size = round(trial_size - 0.5, 2)

            if not fits:
                applied_size = EDITOR_WIDGET_MIN_FONT_SIZE
                try:
                    leftover = _probe_widget_text_fit(
                        page_width=page_width,
                        page_height=page_height,
                        rect=inner_rect,
                        text=new_value,
                        font_size=applied_size,
                        font_name=chosen_font,
                        color_rgb=chosen_color,
                        field_flags=field_flags,
                    )
                except Exception as exc:
                    raise HTTPException(
                        status_code=400, detail="Failed to render replacement text in the form field."
                    ) from exc
                if leftover < 0:
                    warnings.append(
                        f"Replacement text still overflowed this form field at minimum {EDITOR_WIDGET_MIN_FONT_SIZE:.1f}pt."
                    )

            if applied_size < start_size - 1e-9:
                warnings.append(
                    f"Form field font size reduced from {start_size:.1f}pt to {applied_size:.1f}pt to fit."
                )

    widget.field_value = new_value
    widget.text_font = chosen_font
    widget.text_fontsize = applied_size if new_value else start_size
    widget.text_color = chosen_color
    try:
        widget.update()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Failed to update text field value.") from exc

    return True, list(dict.fromkeys(warnings))


def _apply_editor_edit(doc: fitz.Document, page_index: int, body: ApplyEditRequest) -> list[str]:
    page = doc[page_index]
    chars, page_default_style = _extract_editor_chars(page)
    if not chars:
        raise HTTPException(status_code=400, detail="No editable text found on this page.")

    start_idx, end_idx = _resolve_char_range(chars, body.start_char_id, body.end_char_id)
    selected_chars = chars[start_idx : end_idx + 1]

    pad = 0.25
    x0 = min(c.bbox[0] for c in selected_chars) - pad
    y0 = min(c.bbox[1] for c in selected_chars) - pad
    x1 = max(c.bbox[2] for c in selected_chars) + pad
    y1 = max(c.bbox[3] for c in selected_chars) + pad
    selection_rect = fitz.Rect(x0, y0, x1, y1) & page.rect
    if selection_rect.width < 1.0 or selection_rect.height < 1.0:
        raise HTTPException(status_code=400, detail="Selection rectangle is too small to edit.")

    handled_as_widget, widget_warnings = _apply_widget_edit_if_possible(
        page=page,
        selected_chars=selected_chars,
        selection_rect=selection_rect,
        replacement_text=body.replacement_text,
        style_override=body.style_override,
    )
    if handled_as_widget:
        return widget_warnings

    warnings: list[str] = []
    if body.boundary_box:
        custom_rect = _apply_boundary_padding(selection_rect, body.boundary_box, page.rect)
        if not _intersects_all_selected(custom_rect, selected_chars):
            custom_rect = fitz.Rect(
                min(custom_rect.x0, selection_rect.x0),
                min(custom_rect.y0, selection_rect.y0),
                max(custom_rect.x1, selection_rect.x1),
                max(custom_rect.y1, selection_rect.y1),
            ) & page.rect
            warnings.append("Custom boundary box was expanded to fully cover the selected text.")
        selection_rect = custom_rect
        selected_ids = {char.char_id for char in selected_chars}
        overlap_count = sum(
            1
            for char in chars
            if (
                char.char_id not in selected_ids
                and _rect_meaningfully_overlaps_char(selection_rect, char)
                and not _is_probable_duplicate_selected_char(char, selected_chars)
            )
        )
        if overlap_count >= 2:
            warnings.append(
                "Custom boundary box overlaps nearby text. Nearby text inside the box may be replaced/redacted."
            )
    else:
        selection_rect = _tighten_selection_rect_against_unselected_chars(
            selection_rect=selection_rect,
            selected_chars=selected_chars,
            all_chars=chars,
            page_rect=page.rect,
        )
    if selection_rect.width < 0.2 or selection_rect.height < 0.2:
        raise HTTPException(status_code=400, detail="Selection rectangle collapsed while avoiding nearby text.")

    selected_style = _dominant_style(selected_chars, page_default_style)
    final_style = _merge_styles(selected_style, body.style_override)
    user_fallback_font = (
        body.style_override.font_name.strip()
        if body.style_override and body.style_override.font_name and body.style_override.font_name.strip()
        else None
    )
    final_font_name = selected_style.font_name or page_default_style.font_name or "helv"
    final_font_size = max(float(final_style.font_size or page_default_style.font_size or 12.0), 1.0)
    final_color = _clamp_rgb01(final_style.color_rgb or (0.0, 0.0, 0.0))
    fixed_size_override = bool(body.style_override and body.style_override.font_size is not None)
    chosen_font = final_font_name

    if not body.replacement_text:
        page.add_redact_annot(selection_rect, fill=(1, 1, 1))
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
        return warnings

    has_line_breaks = ("\n" in body.replacement_text) or ("\r" in body.replacement_text)
    first_origin = selected_chars[0].origin if selected_chars else None
    if first_origin and not has_line_breaks and _selected_chars_are_single_line(selected_chars):
        chosen_size = final_font_size if fixed_size_override else max(final_font_size, EDITOR_MIN_FONT_SIZE)
        applied_size = chosen_size
        probe_leftover = float("-inf")

        def _probe_single_line_width(*, font_size: float) -> float:
            nonlocal chosen_font
            try:
                return _text_width_leftover(
                    body.replacement_text,
                    rect=selection_rect,
                    font_name=chosen_font,
                    font_size=font_size,
                )
            except Exception as exc:
                current_key = chosen_font.casefold()
                if user_fallback_font and user_fallback_font.casefold() != current_key:
                    chosen_font = user_fallback_font
                    warnings.append("Original font could not be used. Applied requested fallback font.")
                    return _probe_single_line_width(font_size=font_size)
                if current_key != "helv":
                    chosen_font = "helv"
                    if user_fallback_font and current_key == user_fallback_font.casefold():
                        warnings.append("Requested fallback font could not be used. Applied Helvetica fallback.")
                    else:
                        warnings.append("Original font could not be used. Applied Helvetica fallback.")
                    return _text_width_leftover(
                        body.replacement_text,
                        rect=selection_rect,
                        font_name=chosen_font,
                        font_size=font_size,
                    )
                raise HTTPException(status_code=400, detail="Failed to measure replacement text.") from exc

        if fixed_size_override:
            probe_leftover = _probe_single_line_width(font_size=applied_size)
            if probe_leftover < 0:
                warnings.append(f"Replacement text overflowed at fixed override font size {applied_size:.1f}pt.")
        else:
            fits = False
            while chosen_size >= EDITOR_MIN_FONT_SIZE - 1e-9:
                probe_leftover = _probe_single_line_width(font_size=chosen_size)
                if probe_leftover >= 0:
                    applied_size = chosen_size
                    fits = True
                    break
                chosen_size = round(chosen_size - 0.5, 2)

            if not fits:
                applied_size = EDITOR_MIN_FONT_SIZE
                probe_leftover = _probe_single_line_width(font_size=applied_size)
                if probe_leftover < 0:
                    warnings.append(
                        f"Replacement text still overflowed at minimum {EDITOR_MIN_FONT_SIZE:.1f}pt font size."
                    )

            if applied_size < final_font_size - 1e-9:
                warnings.append(f"Font size reduced from {final_font_size:.1f}pt to {applied_size:.1f}pt to fit.")

        if probe_leftover < 0:
            warnings.append(
                "Replacement was not applied because the text does not fit in the selected area. "
                "Increase the boundary box or reduce the font size."
            )
            return list(dict.fromkeys(warnings))

        page.add_redact_annot(selection_rect, fill=(1, 1, 1))
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

        insert_point = fitz.Point(float(first_origin[0]), float(first_origin[1]))
        insert_kwargs: dict[str, object] = {
            "fontsize": applied_size,
            "fontname": chosen_font,
            "color": final_color,
        }
        try:
            page.insert_text(insert_point, body.replacement_text, **insert_kwargs)
        except Exception as exc:
            current_key = chosen_font.casefold()
            if user_fallback_font and user_fallback_font.casefold() != current_key:
                chosen_font = user_fallback_font
                warnings.append("Original font could not be used. Applied requested fallback font.")
                insert_kwargs["fontname"] = chosen_font
                page.insert_text(insert_point, body.replacement_text, **insert_kwargs)
            elif current_key != "helv":
                chosen_font = "helv"
                warnings.append("Original font could not be used. Applied Helvetica fallback.")
                insert_kwargs["fontname"] = chosen_font
                page.insert_text(insert_point, body.replacement_text, **insert_kwargs)
            else:
                raise HTTPException(status_code=400, detail="Failed to insert replacement text.") from exc

        return list(dict.fromkeys(warnings))

    chosen_size = final_font_size if fixed_size_override else max(final_font_size, EDITOR_MIN_FONT_SIZE)
    applied_size = chosen_size
    applied_line_height: float | None = None
    page_width = float(page.rect.width)
    page_height = float(page.rect.height)

    fit_options = body.fit_options or EditorFitOptions()
    spacing_first = fit_options.mode == "spacing_then_font"
    line_height_trials = (
        _line_height_candidates(min_line_height=fit_options.min_line_height, step=fit_options.line_height_step)
        if spacing_first
        else [None]
    )

    def _probe_with_fallback(
        *,
        font_size: float,
        line_height: float | None,
        detail: str,
    ) -> float:
        nonlocal chosen_font
        try:
            return _probe_textbox_leftover(
                page_width=page_width,
                page_height=page_height,
                rect=selection_rect,
                text=body.replacement_text,
                font_size=font_size,
                font_name=chosen_font,
                color_rgb=final_color,
                line_height=line_height,
            )
        except Exception as exc:
            current_key = chosen_font.casefold()
            if user_fallback_font and user_fallback_font.casefold() != current_key:
                chosen_font = user_fallback_font
                warnings.append("Original font could not be used. Applied requested fallback font.")
                return _probe_with_fallback(font_size=font_size, line_height=line_height, detail=detail)
            if current_key != "helv":
                chosen_font = "helv"
                if user_fallback_font and current_key == user_fallback_font.casefold():
                    warnings.append("Requested fallback font could not be used. Applied Helvetica fallback.")
                else:
                    warnings.append("Original font could not be used. Applied Helvetica fallback.")
                try:
                    return _probe_textbox_leftover(
                        page_width=page_width,
                        page_height=page_height,
                        rect=selection_rect,
                        text=body.replacement_text,
                        font_size=font_size,
                        font_name=chosen_font,
                        color_rgb=final_color,
                        line_height=line_height,
                    )
                except Exception as inner_exc:
                    raise HTTPException(status_code=400, detail=detail) from inner_exc
            raise HTTPException(status_code=400, detail=detail) from exc

    probe_leftover = -1.0
    if fixed_size_override:
        for line_height in line_height_trials:
            probe_leftover = _probe_with_fallback(
                font_size=applied_size,
                line_height=line_height,
                detail="Failed to render replacement text with selected style.",
            )
            if probe_leftover >= 0:
                applied_line_height = line_height
                break
        if probe_leftover < 0:
            warnings.append(f"Replacement text overflowed at fixed override font size {applied_size:.1f}pt.")
            applied_line_height = line_height_trials[-1]
    else:
        fits = False
        while chosen_size >= EDITOR_MIN_FONT_SIZE - 1e-9:
            for line_height in line_height_trials:
                probe_leftover = _probe_with_fallback(
                    font_size=chosen_size,
                    line_height=line_height,
                    detail="Failed to render replacement text with selected style.",
                )
                if probe_leftover >= 0:
                    fits = True
                    applied_size = chosen_size
                    applied_line_height = line_height
                    break
            if fits:
                break
            chosen_size = round(chosen_size - 0.5, 2)

        if not fits:
            applied_size = EDITOR_MIN_FONT_SIZE
            best_leftover = float("-inf")
            best_line_height: float | None = line_height_trials[-1]
            for line_height in line_height_trials:
                probe_leftover = _probe_with_fallback(
                    font_size=applied_size,
                    line_height=line_height,
                    detail="Failed to render replacement text at minimum font size.",
                )
                if probe_leftover > best_leftover:
                    best_leftover = probe_leftover
                    best_line_height = line_height
            probe_leftover = best_leftover
            applied_line_height = best_line_height
            if probe_leftover < 0:
                warnings.append(
                    f"Replacement text still overflowed at minimum {EDITOR_MIN_FONT_SIZE:.1f}pt font size."
                )

        if applied_size < final_font_size - 1e-9:
            warnings.append(f"Font size reduced from {final_font_size:.1f}pt to {applied_size:.1f}pt to fit.")
    if spacing_first and applied_line_height is not None and applied_line_height < 1.0 - 1e-9:
        warnings.append(f"Line spacing reduced to {applied_line_height * 100:.0f}% to fit.")

    if probe_leftover < 0:
        warnings.append(
            "Replacement was not applied because the text does not fit in the selected area. "
            "Increase the boundary box or reduce the font size."
        )
        return list(dict.fromkeys(warnings))

    page.add_redact_annot(selection_rect, fill=(1, 1, 1))
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)

    try:
        insert_kwargs: dict[str, object] = {
            "fontsize": applied_size,
            "fontname": chosen_font,
            "color": final_color,
            "align": fitz.TEXT_ALIGN_LEFT,
        }
        if applied_line_height is not None:
            insert_kwargs["lineheight"] = applied_line_height
        page.insert_textbox(
            selection_rect,
            body.replacement_text,
            **insert_kwargs,
        )
    except Exception as exc:
        current_key = chosen_font.casefold()
        if user_fallback_font and user_fallback_font.casefold() != current_key:
            chosen_font = user_fallback_font
            warnings.append("Original font could not be used. Applied requested fallback font.")
            insert_kwargs["fontname"] = chosen_font
            try:
                page.insert_textbox(selection_rect, body.replacement_text, **insert_kwargs)
            except Exception as inner_exc:
                if chosen_font.casefold() != "helv":
                    chosen_font = "helv"
                    warnings.append(
                        "Requested fallback font could not be used. Applied Helvetica fallback."
                    )
                    insert_kwargs["fontname"] = chosen_font
                    page.insert_textbox(selection_rect, body.replacement_text, **insert_kwargs)
                else:
                    raise HTTPException(status_code=400, detail="Failed to insert replacement text.") from inner_exc
        elif current_key != "helv":
            chosen_font = "helv"
            warnings.append("Original font could not be used. Applied Helvetica fallback.")
            insert_kwargs["fontname"] = chosen_font
            page.insert_textbox(selection_rect, body.replacement_text, **insert_kwargs)
        else:
            raise HTTPException(status_code=400, detail="Failed to insert replacement text.") from exc

    return list(dict.fromkeys(warnings))


def _build_editor_model(draft: EditorDraft) -> EditorModelResponse:
    doc = _open_pdf_or_400(draft.draft_pdf_path)
    try:
        if draft.page_index < 0 or draft.page_index >= doc.page_count:
            raise HTTPException(status_code=400, detail="Editor page index is out of range.")
        page = doc[draft.page_index]
        chars, default_style = _extract_editor_chars(page)
        return EditorModelResponse(
            session_id=draft.session_id,
            page_index=draft.page_index,
            page_count=doc.page_count,
            revision=draft.revision,
            page_width=float(page.rect.width),
            page_height=float(page.rect.height),
            preview_url=(
                f"/api/session/{draft.session_id}/preview/{draft.page_index}"
                f"?scale=1.5&draft=1&revision={draft.revision}"
            ),
            chars=chars,
            default_style=default_style,
            supported_fallback_fonts=list(SUPPORTED_FALLBACK_FONT_NAMES),
            warnings=list(draft.warnings),
        )
    finally:
        doc.close()


def _new_editor_draft(session_id: str, page_index: int) -> EditorDraft:
    _cleanup_draft(session_id, page_index)
    editor_path = _editor_dir(session_id, page_index)
    editor_path.mkdir(parents=True, exist_ok=True)

    source_pdf = _validate_session(session_id)
    draft_pdf = editor_path / "draft.pdf"
    shutil.copyfile(source_pdf, draft_pdf)
    draft = EditorDraft(session_id=session_id, page_index=page_index, draft_pdf_path=draft_pdf, revision=0)
    EDITOR_DRAFTS[_editor_key(session_id, page_index)] = draft
    return draft


def _frontend_file_response(filename: str, media_type: str) -> FileResponse:
    file_path = STATIC_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Frontend asset not found.")
    return FileResponse(
        file_path,
        media_type=media_type,
        headers={
            "Cache-Control": "no-store, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@app.get("/")
def frontend_index() -> FileResponse:
    return _frontend_file_response("index.html", "text/html")


@app.get("/index.html")
def frontend_index_html() -> FileResponse:
    return _frontend_file_response("index.html", "text/html")


@app.get("/app.js")
def frontend_app_js() -> FileResponse:
    return _frontend_file_response("app.js", "text/javascript")


@app.get("/styles.css")
def frontend_styles_css() -> FileResponse:
    return _frontend_file_response("styles.css", "text/css")


@app.get("/api/health")
def health() -> dict[str, Literal["ok"]]:
    return {"status": "ok"}


@app.post("/api/upload", response_model=SessionInfo)
async def upload_pdf(request: Request, x_filename: str | None = Header(default=None)) -> SessionInfo:
    filename = _normalize_pdf_name(x_filename or "document.pdf")
    content_type = request.headers.get("content-type", "")
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    content = await _read_upload_bytes(request)
    if not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Uploaded file is not a PDF.")

    session_id = str(uuid.uuid4())
    session_dir = _session_dir(session_id)
    session_dir.mkdir(parents=True, exist_ok=False)
    pdf_path = _session_pdf(session_id)
    pdf_path.write_bytes(content)
    _session_filename(session_id).write_text(filename, encoding="utf-8")

    doc = _open_pdf_or_400(pdf_path)
    page_count = doc.page_count
    doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=page_count)


@app.get("/api/session/{session_id}", response_model=SessionInfo)
def session_info(session_id: str) -> SessionInfo:
    pdf_path = _validate_session(session_id)
    filename = _read_original_name(session_id)
    doc = _open_pdf_or_400(pdf_path)
    page_count = doc.page_count
    doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=page_count)


@app.post("/api/session/{session_id}/rename", response_model=SessionInfo)
def rename_session(session_id: str, body: RenameSessionRequest) -> SessionInfo:
    pdf_path = _validate_session(session_id)
    filename = _normalize_pdf_name(body.filename)
    _session_filename(session_id).write_text(filename, encoding="utf-8")
    doc = _open_pdf_or_400(pdf_path)
    page_count = doc.page_count
    doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=page_count)


@app.post("/api/session/{session_id}/replace-text", response_model=ReplaceTextResponse)
def replace_text(session_id: str, body: ReplaceTextRequest) -> ReplaceTextResponse:
    pdf_path = _validate_session(session_id)
    doc = _open_pdf_or_400(pdf_path)
    total_replacements = 0
    has_x = body.start_x_ratio is not None
    has_y = body.start_y_ratio is not None
    has_page = body.start_page_index is not None

    if has_x != has_y:
        doc.close()
        raise HTTPException(status_code=400, detail="start_x_ratio and start_y_ratio must both be set.")
    if (has_x or has_y) and not has_page:
        doc.close()
        raise HTTPException(status_code=400, detail="start_page_index is required with start coordinates.")
    if has_page and body.start_page_index >= doc.page_count:
        doc.close()
        raise HTTPException(status_code=400, detail="start_page_index out of range.")

    for page_index in range(doc.page_count):
        page = doc[page_index]
        found_rects = sorted(page.search_for(body.find_text), key=lambda r: (r.y0, r.x0))
        if not found_rects:
            continue

        accepted_rects: list[fitz.Rect] = []
        for rect in found_rects:
            if not _is_rect_after_anchor(
                page_index=page_index,
                page=page,
                rect=rect,
                start_page_index=body.start_page_index,
                start_x_ratio=body.start_x_ratio,
                start_y_ratio=body.start_y_ratio,
            ):
                continue
            if body.case_sensitive:
                extracted = page.get_textbox(rect).strip()
                if extracted != body.find_text:
                    continue
            page.add_redact_annot(rect, fill=(1, 1, 1))
            accepted_rects.append(rect)
            total_replacements += 1

        if accepted_rects:
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
            if body.replace_text:
                for rect in accepted_rects:
                    if rect.width < 2 or rect.height < 2:
                        continue
                    page.insert_text(
                        fitz.Point(rect.x0, rect.y1 - 1),
                        body.replace_text,
                        fontsize=max(6, rect.height * 0.75),
                        color=(0, 0, 0),
                        fontname="helv",
                    )

    _save_overwrite(doc, pdf_path)
    page_count = doc.page_count
    doc.close()
    return ReplaceTextResponse(replacements=total_replacements, page_count=page_count)


@app.post("/api/session/{session_id}/organize", response_model=SessionInfo)
def organize_pages(session_id: str, body: OrganizeRequest) -> SessionInfo:
    pdf_path = _validate_session(session_id)
    filename = _read_original_name(session_id)
    doc = _open_pdf_or_400(pdf_path)
    page_count = doc.page_count

    if not body.order:
        doc.close()
        raise HTTPException(status_code=400, detail="order cannot be empty.")
    if any(i < 0 or i >= page_count for i in body.order):
        doc.close()
        raise HTTPException(status_code=400, detail="order contains out-of-range page indices.")

    doc.select(body.order)
    _save_overwrite(doc, pdf_path)
    new_count = doc.page_count
    doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=new_count)


@app.post("/api/session/{session_id}/append", response_model=SessionInfo)
def append_pdf(session_id: str, body: AppendRequest) -> SessionInfo:
    target_pdf = _validate_session(session_id)
    source_pdf = _validate_session(body.source_session_id)
    filename = _read_original_name(session_id)

    if session_id == body.source_session_id:
        raise HTTPException(status_code=400, detail="Source and target session must be different.")

    target_doc = _open_pdf_or_400(target_pdf)
    source_doc = _open_pdf_or_400(source_pdf)
    target_doc.insert_pdf(source_doc)
    _save_overwrite(target_doc, target_pdf)
    page_count = target_doc.page_count
    source_doc.close()
    target_doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=page_count)


@app.get("/api/session/{session_id}/preview/{page_index}")
def preview_page(
    session_id: str,
    page_index: int,
    scale: float = Query(default=0.35, ge=0.1, le=4.0),
    draft: bool = Query(default=False),
    revision: int | None = Query(default=None),
) -> FileResponse:
    if draft:
        draft_state = _require_draft(session_id, page_index)
        pdf_path = draft_state.draft_pdf_path
        target_dir = _editor_dir(session_id, page_index) / "preview"
        effective_revision = draft_state.revision if revision is None else revision
    else:
        pdf_path = _validate_session(session_id)
        target_dir = _session_dir(session_id)
        effective_revision = revision

    doc = _open_pdf_or_400(pdf_path)
    if page_index < 0 or page_index >= doc.page_count:
        doc.close()
        raise HTTPException(status_code=404, detail="Page not found.")

    page = doc[page_index]
    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
    target_dir.mkdir(parents=True, exist_ok=True)
    scale_key = f"{scale:.2f}".replace(".", "_")
    if draft:
        png_name = f"preview_draft_{page_index}_{scale_key}_r{effective_revision}.png"
    else:
        png_name = f"preview_{page_index}_{scale_key}.png"
    png_path = target_dir / png_name
    pix.save(png_path)
    doc.close()
    return FileResponse(png_path, media_type="image/png")


@app.post("/api/session/{session_id}/page/{page_index}/editor/start", response_model=EditorModelResponse)
def editor_start(session_id: str, page_index: int) -> EditorModelResponse:
    pdf_path = _validate_session(session_id)
    doc = _open_pdf_or_400(pdf_path)
    if page_index < 0 or page_index >= doc.page_count:
        doc.close()
        raise HTTPException(status_code=404, detail="Page not found.")
    doc.close()
    draft = _new_editor_draft(session_id, page_index)
    return _build_editor_model(draft)


@app.get("/api/session/{session_id}/page/{page_index}/editor/model", response_model=EditorModelResponse)
def editor_model(session_id: str, page_index: int) -> EditorModelResponse:
    draft = _require_draft(session_id, page_index)
    return _build_editor_model(draft)


@app.post("/api/session/{session_id}/page/{page_index}/editor/apply", response_model=EditorModelResponse)
def editor_apply(session_id: str, page_index: int, body: ApplyEditRequest) -> EditorModelResponse:
    draft = _require_draft(session_id, page_index)
    if body.revision != draft.revision:
        raise HTTPException(
            status_code=409,
            detail=f"Revision mismatch. Expected {draft.revision}, got {body.revision}.",
        )

    undo_snapshot = _snapshot_current_pdf(draft, draft.undo_stack, "undo")
    doc = _open_pdf_or_400(draft.draft_pdf_path)
    try:
        if page_index < 0 or page_index >= doc.page_count:
            raise HTTPException(status_code=404, detail="Page not found.")
        warnings = _apply_editor_edit(doc, page_index, body)
        _save_overwrite(doc, draft.draft_pdf_path)
    except Exception:
        doc.close()
        if draft.undo_stack and draft.undo_stack[-1] == undo_snapshot:
            stale = draft.undo_stack.pop()
            if stale.exists():
                stale.unlink()
        raise
    doc.close()

    _cleanup_paths(draft.redo_stack)
    draft.revision += 1
    draft.warnings = warnings
    return _build_editor_model(draft)


@app.post("/api/session/{session_id}/page/{page_index}/editor/whiteout", response_model=EditorModelResponse)
def editor_whiteout(session_id: str, page_index: int, body: WhiteoutRequest) -> EditorModelResponse:
    draft = _require_draft(session_id, page_index)
    if body.revision != draft.revision:
        raise HTTPException(
            status_code=409,
            detail=f"Revision mismatch. Expected {draft.revision}, got {body.revision}.",
        )

    undo_snapshot = _snapshot_current_pdf(draft, draft.undo_stack, "undo")
    doc = _open_pdf_or_400(draft.draft_pdf_path)
    page_had_annots = False
    page_had_widgets = False
    try:
        if page_index < 0 or page_index >= doc.page_count:
            raise HTTPException(status_code=404, detail="Page not found.")
        page = doc[page_index]
        whiteout_rect = _normalize_image_rect_to_page(
            page_rect=page.rect,
            x0=body.x0,
            y0=body.y0,
            x1=body.x1,
            y1=body.y1,
        )
        if whiteout_rect.width < 1.0 or whiteout_rect.height < 1.0:
            raise HTTPException(status_code=400, detail="Whiteout rectangle is too small.")

        page_had_annots = _page_has_annots(page)
        page_had_widgets = _page_has_widgets(page)
        if page_had_annots or page_had_widgets:
            doc.bake(annots=page_had_annots, widgets=page_had_widgets)
            page = doc[page_index]

        page.add_redact_annot(whiteout_rect, fill=(1, 1, 1))
        page.apply_redactions(
            images=fitz.PDF_REDACT_IMAGE_PIXELS,
            graphics=fitz.PDF_REDACT_LINE_ART_NONE,
            text=fitz.PDF_REDACT_TEXT_NONE,
        )
        page.draw_rect(
            whiteout_rect,
            color=None,
            fill=(1, 1, 1),
            width=0,
            overlay=True,
        )
        _save_overwrite(doc, draft.draft_pdf_path)
    except HTTPException:
        doc.close()
        if draft.undo_stack and draft.undo_stack[-1] == undo_snapshot:
            stale = draft.undo_stack.pop()
            if stale.exists():
                stale.unlink()
        raise
    except Exception as exc:
        doc.close()
        if draft.undo_stack and draft.undo_stack[-1] == undo_snapshot:
            stale = draft.undo_stack.pop()
            if stale.exists():
                stale.unlink()
        raise HTTPException(status_code=400, detail="Failed to apply whiteout.") from exc
    doc.close()

    _cleanup_paths(draft.redo_stack)
    draft.revision += 1
    draft.warnings = []
    if page_had_annots or page_had_widgets:
        draft.warnings.append(
            "Flattened PDF annotations or form fields on this page so whiteout can affect their visible pixels."
        )
    return _build_editor_model(draft)


@app.post(
    "/api/session/{session_id}/page/{page_index}/editor/insert-image",
    response_model=EditorModelResponse,
)
async def editor_insert_image(
    session_id: str,
    page_index: int,
    request: Request,
) -> EditorModelResponse:
    content_type = request.headers.get("content-type", "")
    boundary = _extract_multipart_boundary(content_type)
    if not boundary:
        raise HTTPException(status_code=400, detail="Expected multipart/form-data request.")
    form_fields, form_files = _parse_multipart_form_data(await request.body(), boundary)

    try:
        revision = int(form_fields["revision"])
        x0 = float(form_fields["x0"])
        y0 = float(form_fields["y0"])
        x1 = float(form_fields["x1"])
        y1 = float(form_fields["y1"])
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=f"Missing required field: {exc.args[0]}.") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Invalid numeric values in image insert request.") from exc

    preserve_widgets = _parse_bool_form_field(
        form_fields.get("preserve_widgets"),
        default=True,
        field_name="preserve_widgets",
    )

    file_entry = form_files.get("image_file")
    if not file_entry:
        raise HTTPException(status_code=400, detail="Missing uploaded image file.")
    _, image_bytes, _ = file_entry

    draft = _require_draft(session_id, page_index)
    if revision != draft.revision:
        raise HTTPException(
            status_code=409,
            detail=f"Revision mismatch. Expected {draft.revision}, got {revision}.",
        )

    _validate_editor_image_payload(image_bytes)

    undo_snapshot = _snapshot_current_pdf(draft, draft.undo_stack, "undo")
    doc = _open_pdf_or_400(draft.draft_pdf_path)
    page_has_widgets = False
    removed_button_widgets = 0
    overlapping_preserved_widgets = 0
    try:
        if page_index < 0 or page_index >= doc.page_count:
            raise HTTPException(status_code=404, detail="Page not found.")
        page = doc[page_index]
        image_rect = _normalize_image_rect_to_page(
            page_rect=page.rect,
            x0=x0,
            y0=y0,
            x1=x1,
            y1=y1,
        )
        if image_rect.width < EDITOR_MIN_IMAGE_SIDE_PT or image_rect.height < EDITOR_MIN_IMAGE_SIDE_PT:
            raise HTTPException(status_code=400, detail="Image placement rectangle is too small.")

        page_has_annots = _page_has_annots(page)
        page_has_widgets = _page_has_widgets(page)
        if preserve_widgets and page_has_widgets:
            removed_button_widgets, overlapping_preserved_widgets = _remove_overlapping_button_widgets(
                page,
                image_rect,
            )
            if removed_button_widgets:
                page = doc[page_index]
        if page_has_annots or (page_has_widgets and not preserve_widgets):
            # Non-widget annotations render above page contents in many viewers.
            # Widgets also render above page content, but baking them removes form editability.
            doc.bake(annots=page_has_annots, widgets=(page_has_widgets and not preserve_widgets))
            page = doc[page_index]

        page.insert_image(image_rect, stream=image_bytes, keep_proportion=False, overlay=True)
        _save_overwrite(doc, draft.draft_pdf_path)
    except HTTPException:
        doc.close()
        if draft.undo_stack and draft.undo_stack[-1] == undo_snapshot:
            stale = draft.undo_stack.pop()
            if stale.exists():
                stale.unlink()
        raise
    except Exception as exc:
        doc.close()
        if draft.undo_stack and draft.undo_stack[-1] == undo_snapshot:
            stale = draft.undo_stack.pop()
            if stale.exists():
                stale.unlink()
        raise HTTPException(status_code=400, detail="Failed to insert image into page.") from exc
    doc.close()

    _cleanup_paths(draft.redo_stack)
    draft.revision += 1
    draft.warnings = []
    if preserve_widgets:
        if page_has_widgets:
            draft.warnings.append(
                "Preserved PDF form fields so they remain editable in Preview."
            )
        if removed_button_widgets:
            draft.warnings.append(
                "Removed overlapping button/image placeholder fields so the image can appear on top "
                "while preserving other form fields."
            )
        if overlapping_preserved_widgets:
            draft.warnings.append(
                "Preserved overlapping PDF form fields so they remain editable in Preview. "
                "The image may appear behind those fields."
            )
    elif page_has_widgets:
        draft.warnings.append(
            "Flattened PDF form fields so the image can appear on top. "
            "Those fields may no longer be editable in Preview."
        )
    return _build_editor_model(draft)


@app.post("/api/session/{session_id}/page/{page_index}/editor/undo", response_model=EditorModelResponse)
def editor_undo(session_id: str, page_index: int) -> EditorModelResponse:
    draft = _require_draft(session_id, page_index)
    if not draft.undo_stack:
        raise HTTPException(status_code=400, detail="Nothing to undo.")

    _snapshot_current_pdf(draft, draft.redo_stack, "redo")
    snapshot_path = draft.undo_stack.pop()
    shutil.copyfile(snapshot_path, draft.draft_pdf_path)
    if snapshot_path.exists():
        snapshot_path.unlink()
    draft.revision += 1
    draft.warnings = []
    return _build_editor_model(draft)


@app.post("/api/session/{session_id}/page/{page_index}/editor/redo", response_model=EditorModelResponse)
def editor_redo(session_id: str, page_index: int) -> EditorModelResponse:
    draft = _require_draft(session_id, page_index)
    if not draft.redo_stack:
        raise HTTPException(status_code=400, detail="Nothing to redo.")

    _snapshot_current_pdf(draft, draft.undo_stack, "undo")
    snapshot_path = draft.redo_stack.pop()
    shutil.copyfile(snapshot_path, draft.draft_pdf_path)
    if snapshot_path.exists():
        snapshot_path.unlink()
    draft.revision += 1
    draft.warnings = []
    return _build_editor_model(draft)


@app.post("/api/session/{session_id}/page/{page_index}/editor/save", response_model=SessionInfo)
def editor_save(session_id: str, page_index: int) -> SessionInfo:
    draft = _require_draft(session_id, page_index)
    session_pdf = _validate_session(session_id)
    filename = _read_original_name(session_id)

    temp_pdf = session_pdf.with_suffix(".editor-save.tmp.pdf")
    if temp_pdf.exists():
        temp_pdf.unlink()
    shutil.copyfile(draft.draft_pdf_path, temp_pdf)
    os.replace(temp_pdf, session_pdf)

    for key, value in list(EDITOR_DRAFTS.items()):
        if value.session_id == session_id:
            _cleanup_draft(value.session_id, value.page_index)

    doc = _open_pdf_or_400(session_pdf)
    page_count = doc.page_count
    doc.close()
    return SessionInfo(session_id=session_id, filename=filename, page_count=page_count)


@app.post("/api/session/{session_id}/page/{page_index}/editor/cancel", response_model=RevisionResponse)
def editor_cancel(session_id: str, page_index: int) -> RevisionResponse:
    draft = _require_draft(session_id, page_index)
    current_revision = draft.revision
    _cleanup_draft(session_id, page_index)
    return RevisionResponse(revision=current_revision, warnings=[])


@app.get("/api/session/{session_id}/download")
def download_pdf(session_id: str) -> FileResponse:
    pdf_path = _validate_session(session_id)
    filename = _read_original_name(session_id)
    return FileResponse(pdf_path, media_type="application/pdf", filename=filename)


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port, reload=True)
