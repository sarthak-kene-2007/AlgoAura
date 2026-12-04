"""Unit tests for ocr_auditor.ingestion."""

from io import BytesIO

import cv2
import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw
from pptx import Presentation

from ocr_auditor.ingestion import (
    IngestionConfig,
    IngestionError,
    ingest_file,
    split_text_into_chunks,
)
from ocr_auditor.schemas import SourceType


def _create_pdf_bytes(pages_text: list[str]) -> bytes:
    """Build an in-memory multi-page PDF."""
    doc = pymupdf.open()
    for text in pages_text:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=12)
    raw = doc.tobytes()
    doc.close()
    return raw


def _create_scanned_pdf_bytes(text: str) -> bytes:
    """Build a 1-page PDF containing only an embedded image (no selectable text)."""
    canvas = np.full((260, 900, 3), 255, dtype=np.uint8)
    cv2.putText(
        canvas, text, (40, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 0, 0), 2, cv2.LINE_AA
    )
    ok, encoded = cv2.imencode(".png", canvas)
    assert ok

    doc = pymupdf.open()
    page = doc.new_page(width=900, height=260)
    page.insert_image(page.rect, stream=encoded.tobytes())
    raw = doc.tobytes()
    doc.close()
    return raw


def _create_pptx_bytes(slides_content: list[tuple[str, str]]) -> bytes:
    """Build an in-memory PPTX with slide body text and speaker notes."""
    prs = Presentation()
    layout = prs.slide_layouts[1]
    for title, notes in slides_content:
        slide = prs.slides.add_slide(layout)
        slide.shapes.title.text = title
        if notes:
            slide.notes_slide.notes_text_frame.text = notes
    buf = BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_ingest_text_and_markdown_preserves_provenance():
    content = (
        "# Gradient Descent\n\n"
        "Gradient descent updates parameters iteratively opposite the gradient.\n\n"
        "Learning rate controls the step size."
    ).encode("utf-8")

    result = ingest_file(content, "notes.md", workspace_id="ws-1")
    assert result.file_type == "md"
    assert result.source_type == SourceType.TYPED_NOTES
    assert len(result.chunks) == 1
    chunk = result.chunks[0]
    assert chunk.filename == "notes.md"
    assert chunk.page == 1
    assert chunk.metadata["source_type"] == "typed_notes"


def test_ingest_pdf_preserves_page_numbers_and_chunks():
    pdf_bytes = _create_pdf_bytes(
        [
            "Page one covers Chain Rule fundamentals.",
            "Page two covers Backpropagation through layers.",
        ]
    )
    result = ingest_file(pdf_bytes, "textbook.pdf", workspace_id="ws-1")

    assert result.file_type == "pdf"
    assert result.source_type == SourceType.TEXTBOOK
    assert [c.page for c in result.chunks] == [1, 2]
    assert "Chain Rule" in result.chunks[0].text
    assert "Backpropagation" in result.chunks[1].text


def test_ingest_scanned_pdf_routes_through_ocr():
    scanned_pdf = _create_scanned_pdf_bytes("Partial Derivatives")
    result = ingest_file(
        scanned_pdf,
        "scanned.pdf",
        workspace_id="ws-1",
        allow_env_gemini=False,
    )

    assert len(result.chunks) == 1
    assert result.chunks[0].page == 1
    assert "Partial" in result.chunks[0].text
    assert any("processed via OCR" in w for w in result.warnings)


def test_ingest_pptx_extracts_slides_and_speaker_notes():
    pptx_bytes = _create_pptx_bytes(
        [
            ("Slide One: Chain Rule", "Remember derivative of composite functions."),
            ("Slide Two: Learning Rate", ""),
        ]
    )
    result = ingest_file(pptx_bytes, "lecture.pptx", workspace_id="ws-1")

    assert result.file_type == "pptx"
    assert result.source_type == SourceType.SLIDES
    assert [c.page for c in result.chunks] == [1, 2]
    assert "Speaker Notes" in result.chunks[0].text
    assert "Learning Rate" in result.chunks[1].text


def test_ingest_image_uses_preprocess_and_ocr():
    canvas = np.full((300, 900, 3), 255, dtype=np.uint8)
    cv2.putText(
        canvas,
        "Loss Function Gradient",
        (40, 150),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.2,
        (0, 0, 0),
        2,
        cv2.LINE_AA,
    )
    ok, encoded = cv2.imencode(".png", canvas)
    assert ok

    result = ingest_file(
        encoded.tobytes(),
        "student_note.png",
        workspace_id="ws-1",
        allow_env_gemini=False,
    )

    assert result.source_type == SourceType.HANDWRITTEN_NOTES
    assert result.ocr_result is not None
    assert not result.ocr_result.is_empty
    assert len(result.chunks) == 1
    assert "Loss" in result.chunks[0].text


def test_split_text_into_chunks_overlap():
    text = ("Sentence number one. " * 25).strip()
    chunks = split_text_into_chunks(text, chunk_size=120, chunk_overlap=30)

    assert len(chunks) > 2
    # Check overlap exists between consecutive chunks.
    assert chunks[0][-15:] in chunks[1] or chunks[1][:15] in chunks[0]


def test_ingest_handles_empty_unsupported_oversized_and_corrupt_files():
    with pytest.raises(IngestionError, match="empty"):
        ingest_file(b"", "empty.txt", workspace_id="ws-1")

    with pytest.raises(IngestionError, match="Unsupported"):
        ingest_file(b"abc", "archive.zip", workspace_id="ws-1")

    with pytest.raises(IngestionError, match="maximum allowed size"):
        ingest_file(
            b"hello world",
            "big.txt",
            workspace_id="ws-1",
            config=IngestionConfig(max_file_size_bytes=5),
        )

    with pytest.raises(IngestionError, match="Corrupt"):
        ingest_file(b"not a pdf", "broken.pdf", workspace_id="ws-1")

    with pytest.raises(IngestionError, match="Corrupt"):
        ingest_file(b"not a pptx", "broken.pptx", workspace_id="ws-1")

    with pytest.raises(IngestionError, match="Corrupt"):
        ingest_file(b"not an image", "broken.jpg", workspace_id="ws-1")
