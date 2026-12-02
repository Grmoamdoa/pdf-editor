from __future__ import annotations

from typing import Iterable
from urllib.parse import quote

import fitz
import pytest
from fastapi.testclient import TestClient

from app import main


def _make_pdf(lines_by_page: Iterable[list[str]]) -> bytes:
    doc = fitz.open()
    for lines in lines_by_page:
        page = doc.new_page(width=595, height=842)
        y = 90
        for line in lines:
            page.insert_text((72, y), line, fontsize=14, fontname="helv")
            y += 28
    data = doc.tobytes()
    doc.close()
    return data


def _make_form_widget_pdf(
    value: str = "Cacklingly evil text", *, text_color: tuple[float, ...] | None = None
) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 90), "PERSONALITY TRAITS", fontsize=10, fontname="helv")
    widget = fitz.Widget()
    widget.field_name = "PersonalityTraits"
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.field_value = value
    if text_color is not None:
        widget.text_color = text_color
    widget.rect = fitz.Rect(60, 100, 320, 170)
    page.add_widget(widget)
    data = doc.tobytes()
    doc.close()
    return data


def _make_short_singleline_widget_pdf(value: str, *, font_size: float = 14.6) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 90), "CHARACTER NAME", fontsize=10, fontname="helv")
    widget = fitz.Widget()
    widget.field_name = "CharacterName"
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.field_value = value
    widget.text_font = "Helv"
    widget.text_fontsize = font_size
    # Short height reproduces the false-negative insert_textbox probe for single-line widgets.
    widget.rect = fitz.Rect(60, 100, 320, 126)
    page.add_widget(widget)
    data = doc.tobytes()
    doc.close()
    return data


def _make_portrait_placeholder_and_text_widget_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((60, 90), "CHARACTER NAME", fontsize=10, fontname="helv")
    page.insert_text((60, 210), "CHARACTER APPEARANCE", fontsize=10, fontname="helv")

    text_widget = fitz.Widget()
    text_widget.field_name = "CharacterName"
    text_widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    text_widget.field_value = "Aelar"
    text_widget.text_font = "Helv"
    text_widget.text_fontsize = 12
    text_widget.rect = fitz.Rect(60, 100, 320, 128)
    page.add_widget(text_widget)

    placeholder_widget = fitz.Widget()
    placeholder_widget.field_name = "CharacterAppearanceImage"
    placeholder_widget.field_type = fitz.PDF_WIDGET_TYPE_BUTTON
    placeholder_widget.rect = fitz.Rect(60, 230, 260, 430)
    page.add_widget(placeholder_widget)

    data = doc.tobytes()
    doc.close()
    return data


def _make_tight_multiline_widget_pdf(value: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((60, 90), "PERSONALITY TRAITS", fontsize=10, fontname="helv")
    widget = fitz.Widget()
    widget.field_name = "PersonalityTraits"
    widget.field_type = fitz.PDF_WIDGET_TYPE_TEXT
    widget.field_flags = fitz.PDF_TX_FIELD_IS_MULTILINE
    widget.field_value = value
    widget.text_font = "Helv"
    widget.text_fontsize = 6.5
    widget.rect = fitz.Rect(418.625, 130.378, 571.445, 178.979)
    page.add_widget(widget)
    data = doc.tobytes()
    doc.close()
    return data


def _make_tight_line_overlap_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=420, height=220)
    page.insert_text((36, 90), "Email: alex.smith@example.edu", fontsize=16, fontname="helv")
    # Intentionally close vertical spacing so line bboxes overlap.
    page.insert_text((36, 104), "Personal Statement", fontsize=16, fontname="helv")
    data = doc.tobytes()
    doc.close()
    return data


def _make_resume_skills_overlap_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((73, 728.2), "Communication", fontsize=8.9, fontname="helv")
    page.insert_text(
        (73, 737.8),
        "Technical: PHP, MySQL, JavaScript, jQuery, HTML5, CSS",
        fontsize=8.9,
        fontname="helv",
    )
    data = doc.tobytes()
    doc.close()
    return data


def _make_duplicate_text_layer_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=420, height=220)
    # Insert the same text twice at the exact same location to emulate overlapping text layers.
    page.insert_text((36, 90), "alpha beta gamma", fontsize=14, fontname="helv")
    page.insert_text((36, 90), "alpha beta gamma", fontsize=14, fontname="helv")
    data = doc.tobytes()
    doc.close()
    return data


def _make_png_image_bytes(width: int = 96, height: int = 64, color: int = 0xD14D4D) -> bytes:
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, width, height), 0)
    pix.clear_with(color)
    return pix.tobytes("png")


def _make_image_backed_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=320, height=240)
    page.insert_text((80, 80), "visible text", fontsize=16, fontname="helv")
    page.insert_image(
        fitz.Rect(100, 100, 220, 180),
        stream=_make_png_image_bytes(width=120, height=80, color=0xD14D4D),
        keep_proportion=False,
    )
    data = doc.tobytes()
    doc.close()
    return data


def _make_stacked_graphics_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=240, height=180)
    page.draw_rect(fitz.Rect(40, 40, 200, 58), color=None, fill=(0, 0, 0), width=0)
    page.draw_rect(fitz.Rect(40, 100, 200, 118), color=None, fill=(0, 0, 0), width=0)
    data = doc.tobytes()
    doc.close()
    return data


def _extract_text(pdf_bytes: bytes) -> str:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    text = "\n".join(doc[i].get_text() for i in range(doc.page_count))
    doc.close()
    return text


def _upload_pdf(client: TestClient, pdf_bytes: bytes, filename: str = "file.pdf") -> dict:
    response = client.post(
        "/api/upload",
        headers={"content-type": "application/pdf", "x-filename": filename},
        content=pdf_bytes,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _assert_download_filename(download_response, expected_filename: str) -> None:
    content_disposition = download_response.headers["content-disposition"]
    quoted_name = quote(expected_filename)
    assert (
        f'filename="{expected_filename}"' in content_disposition
        or f"filename*=utf-8''{quoted_name}" in content_disposition
    )


def _start_editor(client: TestClient, session_id: str, page_index: int = 0) -> dict:
    response = client.post(f"/api/session/{session_id}/page/{page_index}/editor/start")
    assert response.status_code == 200, response.text
    return response.json()


def _find_char_range(model: dict, target_text: str) -> tuple[str, str]:
    chars = model["chars"]
    combined = "".join(c["text"] for c in chars)
    start_idx = combined.index(target_text)
    end_idx = start_idx + len(target_text) - 1
    return chars[start_idx]["char_id"], chars[end_idx]["char_id"]


def _insert_image(
    client: TestClient,
    session_id: str,
    page_index: int,
    *,
    revision: int,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    image_bytes: bytes | None = None,
    preserve_widgets: bool | None = None,
):
    payload = {
        "revision": str(revision),
        "x0": str(x0),
        "y0": str(y0),
        "x1": str(x1),
        "y1": str(y1),
    }
    if preserve_widgets is not None:
        payload["preserve_widgets"] = "1" if preserve_widgets else "0"
    return client.post(
        f"/api/session/{session_id}/page/{page_index}/editor/insert-image",
        data=payload,
        files={
            "image_file": (
                "insert.png",
                image_bytes if image_bytes is not None else _make_png_image_bytes(),
                "image/png",
            )
        },
    )


def _count_page_images_from_bytes(pdf_bytes: bytes, page_index: int = 0) -> int:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    count = len(doc[page_index].get_images(full=True))
    doc.close()
    return count


def _count_draft_page_images(session_id: str, page_index: int = 0) -> int:
    draft = main.EDITOR_DRAFTS[main._editor_key(session_id, page_index)]
    doc = fitz.open(draft.draft_pdf_path)
    count = len(doc[page_index].get_images(full=True))
    doc.close()
    return count


def _sample_page_rgb(pdf_bytes: bytes, x: int, y: int, page_index: int = 0) -> tuple[int, int, int]:
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    pix = doc[page_index].get_pixmap(matrix=fitz.Matrix(1, 1), alpha=False)
    offset = ((y * pix.width) + x) * pix.n
    rgb = tuple(pix.samples[offset : offset + 3])
    doc.close()
    return rgb


@pytest.fixture(autouse=True)
def _clean_editor_state():
    for draft in list(main.EDITOR_DRAFTS.values()):
        main._cleanup_draft(draft.session_id, draft.page_index)
    yield
    for draft in list(main.EDITOR_DRAFTS.values()):
        main._cleanup_draft(draft.session_id, draft.page_index)


@pytest.fixture
def client() -> TestClient:
    return TestClient(main.app)


def test_editor_start_returns_model_and_preview(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "start.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    assert model["session_id"] == uploaded["session_id"]
    assert model["page_index"] == 0
    assert model["revision"] == 0
    assert model["preview_url"].startswith(f"/api/session/{uploaded['session_id']}/preview/0")
    assert len(model["chars"]) > 0
    assert model["default_style"]["font_name"]
    assert model["default_style"]["font_size"] > 0

    preview = client.get(model["preview_url"])
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/png")


def test_upload_uses_custom_pdf_name_for_session_and_download(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "Renamed Draft")

    assert uploaded["filename"] == "Renamed Draft.pdf"

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    _assert_download_filename(download, "Renamed Draft.pdf")


def test_rename_session_updates_download_name(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "original.pdf")

    rename = client.post(
        f"/api/session/{uploaded['session_id']}/rename",
        json={"filename": "Final Version"},
    )
    assert rename.status_code == 200, rename.text
    assert rename.json()["filename"] == "Final Version.pdf"

    session = client.get(f"/api/session/{uploaded['session_id']}")
    assert session.status_code == 200
    assert session.json()["filename"] == "Final Version.pdf"

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    _assert_download_filename(download, "Final Version.pdf")


def test_single_char_replace_keeps_reasonable_style(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "char_replace.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "H")
    original_char = model["chars"][0]

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "J",
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    updated_text = "".join(c["text"] for c in updated["chars"])
    assert "Hello" not in updated_text
    assert "J" in updated_text
    assert "world" in updated_text
    j_char = next(c for c in updated["chars"] if c["text"] == "J")
    assert abs(j_char["font_size"] - original_char["font_size"]) <= 3.0


def test_multiword_replace_and_delete(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["alpha beta gamma"]]), "multi_replace.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "beta gamma")

    replace_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "delta",
        },
    )
    assert replace_response.status_code == 200, replace_response.text
    replaced = replace_response.json()
    replaced_text = "".join(c["text"] for c in replaced["chars"])
    assert "delta" in replaced_text
    assert "beta" not in replaced_text
    assert "gamma" not in replaced_text

    start_id, end_id = _find_char_range(replaced, "delta")
    delete_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": replaced["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "",
        },
    )
    assert delete_response.status_code == 200, delete_response.text
    deleted = delete_response.json()
    deleted_text = "".join(c["text"] for c in deleted["chars"])
    assert "delta" not in deleted_text


def test_font_shrink_warning_and_overflow_warning(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["short"]]), "warnings.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "short")

    shrink = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "This replacement line is intentionally much longer than short.",
        },
    )
    assert shrink.status_code == 200, shrink.text
    shrink_model = shrink.json()
    assert any("Font size reduced" in warning for warning in shrink_model["warnings"])

    overflow = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": shrink_model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "X" * 800,
        },
    )
    assert overflow.status_code == 200, overflow.text
    overflow_model = overflow.json()
    assert any("overflowed" in warning for warning in overflow_model["warnings"])


def test_fixed_font_override_disables_auto_shrink_for_normal_text(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["short"]]), "fixed_override.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "short")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "This replacement line is intentionally much longer than short.",
            "style_override": {"font_size": 14.0},
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("fixed override font size" in warning for warning in warnings)
    assert not any("Font size reduced" in warning for warning in warnings)


def test_fixed_font_override_overflow_keeps_original_text(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["short"]]), "fixed_override_keep_text.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "short")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "This replacement line is intentionally much longer than short.",
            "style_override": {"font_size": 14.0},
        },
    )
    assert response.status_code == 200, response.text
    result = response.json()
    warnings = result["warnings"]
    assert any("fixed override font size" in warning for warning in warnings)
    assert any("Replacement was not applied" in warning for warning in warnings)
    page_text = "".join(c["text"] for c in result["chars"])
    assert "short" in page_text


def test_spacing_first_fit_reduces_line_spacing_before_font_size(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["short"]]), "spacing_first_fit.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "short")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "Alpha\nBeta\nGamma",
            "style_override": {"font_size": 14.0},
            "fit_options": {
                "mode": "spacing_then_font",
                "min_line_height": 0.72,
                "line_height_step": 0.04,
            },
            "boundary_box": {
                "pad_left": 0,
                "pad_top": 6,
                "pad_right": 0,
                "pad_bottom": 30,
            },
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("Line spacing reduced" in warning for warning in warnings)
    assert not any("Font size reduced" in warning for warning in warnings)
    assert not any("fixed override font size" in warning for warning in warnings)


def test_exact_boundary_box_coordinates_are_supported(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["short"]]), "exact_boundary_coords.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    chars = model["chars"]
    joined = "".join(c["text"] for c in chars)
    start_idx = joined.index("short")
    end_idx = start_idx + len("short") - 1
    selected = chars[start_idx : end_idx + 1]
    x0 = min(ch["bbox"][0] for ch in selected) - 0.5
    y0 = min(ch["bbox"][1] for ch in selected) - 4.0
    x1 = max(ch["bbox"][2] for ch in selected) + 0.5
    y1 = max(ch["bbox"][3] for ch in selected) + 30.0

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": chars[start_idx]["char_id"],
            "end_char_id": chars[end_idx]["char_id"],
            "replacement_text": "Alpha\nBeta\nGamma",
            "fit_options": {
                "mode": "spacing_then_font",
                "min_line_height": 0.72,
                "line_height_step": 0.04,
            },
            "boundary_box": {
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
            },
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    updated_text = "".join(c["text"] for c in updated["chars"])
    assert "Alpha" in updated_text
    assert "short" not in updated_text


def test_duplicate_text_layer_does_not_trigger_false_overlap_warning(client: TestClient):
    uploaded = _upload_pdf(client, _make_duplicate_text_layer_pdf(), "duplicate_layer_boundary.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    chars = model["chars"]
    joined = "".join(c["text"] for c in chars)
    start_idx = joined.index("alpha")
    end_idx = start_idx + len("alpha beta gamma") - 1
    selected = chars[start_idx : end_idx + 1]
    x0 = min(ch["bbox"][0] for ch in selected) - 0.5
    y0 = min(ch["bbox"][1] for ch in selected) - 0.5
    x1 = max(ch["bbox"][2] for ch in selected) + 0.5
    y1 = max(ch["bbox"][3] for ch in selected) + 0.5

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": chars[start_idx]["char_id"],
            "end_char_id": chars[end_idx]["char_id"],
            "replacement_text": "updated text",
            "boundary_box": {
                "x0": x0,
                "y0": y0,
                "x1": x1,
                "y1": y1,
            },
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert not any("overlaps nearby text" in warning for warning in warnings)


def test_undo_redo_and_stale_revision(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["undo redo target"]]), "undo_redo.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "target")

    apply_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "done",
        },
    )
    assert apply_response.status_code == 200, apply_response.text
    updated = apply_response.json()
    assert "done" in "".join(c["text"] for c in updated["chars"])

    stale = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "stale",
        },
    )
    assert stale.status_code == 409

    undo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/undo")
    assert undo_response.status_code == 200, undo_response.text
    undone = undo_response.json()
    assert "target" in "".join(c["text"] for c in undone["chars"])

    redo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/redo")
    assert redo_response.status_code == 200, redo_response.text
    redone = redo_response.json()
    assert "done" in "".join(c["text"] for c in redone["chars"])


def test_editor_insert_image_success_and_save_persists(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "insert_image_save.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    before_download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert before_download.status_code == 200
    before_count = _count_page_images_from_bytes(before_download.content, 0)

    insert_response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=80,
        y0=120,
        x1=240,
        y1=220,
    )
    assert insert_response.status_code == 200, insert_response.text
    updated = insert_response.json()
    assert updated["revision"] == model["revision"] + 1

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    after_count = _count_page_images_from_bytes(download.content, 0)
    assert after_count == before_count + 1


def test_editor_insert_image_preserves_widgets_for_preview_editability(client: TestClient):
    uploaded = _upload_pdf(client, _make_form_widget_pdf("Editable field"), "insert_image_widget_preserve.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    insert_response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=340,
        y0=100,
        x1=500,
        y1=180,
    )
    assert insert_response.status_code == 200, insert_response.text
    warnings = insert_response.json()["warnings"]
    assert any("remain editable in Preview" in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    assert _count_page_images_from_bytes(download.content, 0) >= 1

    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    widgets = list(page.widgets() or [])
    doc.close()

    assert any((widget.field_name or "") == "PersonalityTraits" for widget in widgets)


def test_editor_insert_image_preserve_mode_removes_overlapping_button_placeholder_only(
    client: TestClient,
):
    uploaded = _upload_pdf(
        client,
        _make_portrait_placeholder_and_text_widget_pdf(),
        "insert_image_button_placeholder_smart_preserve.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)

    insert_response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=80,
        y0=250,
        x1=240,
        y1=410,
    )
    assert insert_response.status_code == 200, insert_response.text
    warnings = insert_response.json()["warnings"]
    assert any("button/image placeholder" in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    assert _count_page_images_from_bytes(download.content, 0) >= 1

    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    widgets = list(page.widgets() or [])
    doc.close()

    field_names = {(widget.field_name or "") for widget in widgets}
    assert "CharacterName" in field_names
    assert "CharacterAppearanceImage" not in field_names


def test_editor_insert_image_can_flatten_widgets_to_keep_image_on_top(client: TestClient):
    uploaded = _upload_pdf(client, _make_form_widget_pdf("Editable field"), "insert_image_widget_flatten.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    insert_response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=340,
        y0=100,
        x1=500,
        y1=180,
        preserve_widgets=False,
    )
    assert insert_response.status_code == 200, insert_response.text
    warnings = insert_response.json()["warnings"]
    assert any("Flattened PDF form fields" in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    assert _count_page_images_from_bytes(download.content, 0) >= 1

    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    widgets = list(page.widgets() or [])
    doc.close()

    assert widgets == []


def test_editor_insert_image_revision_mismatch_returns_409(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "insert_image_revision.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"] + 1,
        x0=90,
        y0=140,
        x1=220,
        y1=230,
    )
    assert response.status_code == 409


def test_editor_insert_image_rejects_invalid_rect(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Hello world"]]), "insert_image_rect.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=90,
        y0=140,
        x1=91.5,
        y1=141.0,
    )
    assert response.status_code == 400
    assert "too small" in response.text.lower()


def test_editor_insert_image_undo_redo(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Undo image"]]), "insert_image_undo_redo.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    insert_response = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=80,
        y0=120,
        x1=210,
        y1=210,
    )
    assert insert_response.status_code == 200, insert_response.text
    assert _count_draft_page_images(uploaded["session_id"], 0) >= 1

    undo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/undo")
    assert undo_response.status_code == 200, undo_response.text
    assert _count_draft_page_images(uploaded["session_id"], 0) == 0

    redo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/redo")
    assert redo_response.status_code == 200, redo_response.text
    assert _count_draft_page_images(uploaded["session_id"], 0) >= 1


def test_editor_whiteout_blanks_image_pixels_and_removes_text(client: TestClient):
    uploaded = _upload_pdf(client, _make_image_backed_pdf(), "whiteout_image.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/whiteout",
        json={
            "revision": model["revision"],
            "x0": 95,
            "y0": 68,
            "x1": 185,
            "y1": 150,
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["revision"] == model["revision"] + 1

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text
    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200, download.text
    assert _sample_page_rgb(download.content, 130, 120) == (255, 255, 255)
    outside_image = _sample_page_rgb(download.content, 205, 170)
    assert outside_image != (255, 255, 255)


def test_editor_whiteout_does_not_blank_graphics_above_box(client: TestClient):
    uploaded = _upload_pdf(client, _make_stacked_graphics_pdf(), "whiteout_clipped.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/whiteout",
        json={
            "revision": model["revision"],
            "x0": 35,
            "y0": 95,
            "x1": 205,
            "y1": 123,
        },
    )
    assert response.status_code == 200, response.text

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text
    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200, download.text
    assert _sample_page_rgb(download.content, 80, 49) == (0, 0, 0)
    assert _sample_page_rgb(download.content, 80, 108) == (255, 255, 255)


def test_editor_whiteout_undo_redo(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Undo whiteout"]]), "whiteout_undo.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/whiteout",
        json={
            "revision": model["revision"],
            "x0": 65,
            "y0": 75,
            "x1": 170,
            "y1": 100,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["revision"] == model["revision"] + 1

    undo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/undo")
    assert undo_response.status_code == 200, undo_response.text
    assert undo_response.json()["revision"] == model["revision"] + 2

    redo_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/redo")
    assert redo_response.status_code == 200, redo_response.text
    assert redo_response.json()["revision"] == model["revision"] + 3


def test_editor_insert_multiple_images_same_page(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["Multi image"]]), "insert_image_multi.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)

    first = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=model["revision"],
        x0=80,
        y0=110,
        x1=190,
        y1=190,
    )
    assert first.status_code == 200, first.text
    first_model = first.json()

    second = _insert_image(
        client,
        uploaded["session_id"],
        0,
        revision=first_model["revision"],
        x0=250,
        y0=110,
        x1=360,
        y1=190,
    )
    assert second.status_code == 200, second.text

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    assert _count_page_images_from_bytes(download.content, 0) >= 2


def test_widget_text_edit_updates_field_without_layering(client: TestClient):
    uploaded = _upload_pdf(
        client,
        _make_form_widget_pdf("Cacklingly evil (in secret), and very patient."),
        "widget.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "Cacklingly evil (in secret),")

    apply_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "Quietly manipulative,",
            "style_override": {"font_size": 24.0, "font_name": "Helv"},
        },
    )
    assert apply_response.status_code == 200, apply_response.text
    updated = apply_response.json()
    assert not any("ignored" in warning.lower() for warning in updated["warnings"])
    joined = "".join(c["text"] for c in updated["chars"])
    assert "Quietly manipulative," in joined
    assert "Cacklingly evil" not in joined

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert download.status_code == 200
    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    widgets = list(page.widgets() or [])
    trait_widget = next(w for w in widgets if (w.field_name or "") == "PersonalityTraits")
    assert "Quietly manipulative," in (trait_widget.field_value or "")
    assert "Cacklingly evil" not in (trait_widget.field_value or "")
    assert trait_widget.text_fontsize >= 3.5
    assert trait_widget.text_fontsize <= 24.0
    doc.close()


def test_widget_multiline_autofit_uses_small_safety_margin(client: TestClient):
    trait_value = (
        "Cacklingly evil (in secret)I … speak … slowly … when talking … to idiots, … which … almost … "
        "everyone … is … compared … to me.I’m convinced that people are always trying to steal my "
        "secrets.Curious and power hungry (in secret)."
    )
    uploaded = _upload_pdf(
        client,
        _make_tight_multiline_widget_pdf(trait_value),
        "widget_multiline_margin.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "Cacklingly evil (in secret)")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "Cacklingly evil (in secret)",
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("Form field font size reduced from 6.5pt to 6.0pt to fit." in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    trait_widget = next(w for w in (page.widgets() or []) if (w.field_name or "") == "PersonalityTraits")
    assert abs(float(trait_widget.text_fontsize) - 6.0) < 0.01
    doc.close()


def test_widget_multiline_font_override_still_shrinks_to_prevent_export_clipping(client: TestClient):
    uploaded = _upload_pdf(
        client,
        _make_tight_multiline_widget_pdf("Cacklingly evil (in secret), and very patient."),
        "widget_multiline_fixed_override_fit.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "Cacklingly evil (in secret),")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": (
                "Very long replacement text that should be too large at this forced size for this field. "
                "It needs several wrapped lines so the saved PDF does not clip the lower content."
            ),
            "style_override": {"font_size": 18.0, "font_name": "Helv"},
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert any("Form field font size reduced" in warning for warning in warnings)
    assert not any("fixed override font size" in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    trait_widget = next(w for w in (page.widgets() or []) if (w.field_name or "") == "PersonalityTraits")
    assert float(trait_widget.text_fontsize) < 18.0
    doc.close()


def test_widget_singleline_autofit_does_not_shrink_on_textbox_vertical_false_positive(client: TestClient):
    uploaded = _upload_pdf(
        client,
        _make_short_singleline_widget_pdf("Copy of Stula Mentus", font_size=14.6),
        "widget_singleline_false_positive.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "Copy of Stula Mentus")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "Stula Mentus",
        },
    )
    assert response.status_code == 200, response.text
    warnings = response.json()["warnings"]
    assert not any("Form field font size reduced" in warning for warning in warnings)

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200, save_response.text

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    doc = fitz.open(stream=download.content, filetype="pdf")
    page = doc[0]
    widget = next(w for w in (page.widgets() or []) if (w.field_name or "") == "CharacterName")
    assert abs(float(widget.text_fontsize) - 14.6) < 0.01
    assert (widget.field_value or "") == "Stula Mentus"
    doc.close()


def test_widget_grayscale_text_color_does_not_crash_apply(client: TestClient):
    uploaded = _upload_pdf(
        client,
        _make_form_widget_pdf("Warlock 1", text_color=(0.0,)),
        "widget_grayscale_color.pdf",
    )
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "Warlock 1")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "TEST",
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    joined = "".join(c["text"] for c in updated["chars"])
    assert "TEST" in joined
    assert "Warlock" not in joined


def test_replace_does_not_delete_overlapping_text_on_adjacent_line(client: TestClient):
    uploaded = _upload_pdf(client, _make_tight_line_overlap_pdf(), "tight_overlap_lines.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "alex.smith")

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "TEST",
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    joined = "".join(c["text"] for c in updated["chars"])
    assert "TEST" in joined
    assert "alex.smith" not in joined
    assert "Personal Statement" in joined


def test_single_line_resume_style_replace_uses_baseline_when_line_bboxes_overlap(client: TestClient):
    target = "Technical: PHP, MySQL, JavaScript, jQuery, HTML5, CSS"
    replacement = "Github: https://github.com/Grmoamdoa"
    uploaded = _upload_pdf(client, _make_resume_skills_overlap_pdf(), "resume_skills_overlap.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, target)

    response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": replacement,
        },
    )
    assert response.status_code == 200, response.text
    updated = response.json()
    joined = "".join(c["text"] for c in updated["chars"])
    assert replacement in joined
    assert target not in joined
    assert "Communication" in joined
    assert not any("does not fit" in warning for warning in updated["warnings"])

    github_char = next(c for c in updated["chars"] if c["text"] == "G")
    assert abs(github_char["font_size"] - 8.9) <= 0.2


def test_editor_save_and_cancel(client: TestClient):
    uploaded = _upload_pdf(client, _make_pdf([["save me"]]), "save_cancel.pdf")
    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "save")

    apply_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "keep",
        },
    )
    assert apply_response.status_code == 200

    cancel_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/cancel")
    assert cancel_response.status_code == 200

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    assert "save me" in _extract_text(download.content)

    model = _start_editor(client, uploaded["session_id"], 0)
    start_id, end_id = _find_char_range(model, "save")
    apply_response = client.post(
        f"/api/session/{uploaded['session_id']}/page/0/editor/apply",
        json={
            "revision": model["revision"],
            "start_char_id": start_id,
            "end_char_id": end_id,
            "replacement_text": "keep",
        },
    )
    assert apply_response.status_code == 200

    save_response = client.post(f"/api/session/{uploaded['session_id']}/page/0/editor/save")
    assert save_response.status_code == 200

    download = client.get(f"/api/session/{uploaded['session_id']}/download")
    saved_text = _extract_text(download.content)
    assert "keep" in saved_text
    assert "save" not in saved_text


def test_regression_upload_organize_append_download(client: TestClient):
    first_pdf = _make_pdf([["Page 1"], ["Page 2"]])
    second_pdf = _make_pdf([["Extra"]])
    first = _upload_pdf(client, first_pdf, "first.pdf")
    second = _upload_pdf(client, second_pdf, "second.pdf")

    organize = client.post(
        f"/api/session/{first['session_id']}/organize",
        json={"order": [1, 0]},
    )
    assert organize.status_code == 200, organize.text

    append = client.post(
        f"/api/session/{first['session_id']}/append",
        json={"source_session_id": second["session_id"]},
    )
    assert append.status_code == 200, append.text
    assert append.json()["page_count"] == 3

    thumbnail = client.get(f"/api/session/{first['session_id']}/preview/0")
    assert thumbnail.status_code == 200
    assert thumbnail.headers["content-type"].startswith("image/png")

    download = client.get(f"/api/session/{first['session_id']}/download")
    assert download.status_code == 200
    assert download.headers["content-type"].startswith("application/pdf")
