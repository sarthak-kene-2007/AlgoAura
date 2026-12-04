"""Unified document ingestion for PDF, PPTX, TXT/Markdown, and image files.

Extracts text page-by-page or slide-by-slide, detects scanned PDF pages and
routes them through OCR, preserves provenance metadata (filename, page,
source_type, workspace_id), and splits text into overlapping chunks.
"""

from __future__ import annotations

import hashlib
import os
import re
from dataclasses import dataclass
from io import BytesIO
from zipfile import BadZipFile

import pymupdf
from pptx import Presentation
from pptx.exc import PackageNotFoundError

from ocr_auditor.image_preprocess import (
    ImagePreprocessingError,
    PreprocessConfig,
    preprocess_handwritten_image,
)
from ocr_auditor.interfaces import VisionOCRClient
from ocr_auditor.ocr import OCRConfig, run_handwritten_ocr
from ocr_auditor.schemas import (
    IngestedChunk,
    IngestionResult,
    OCRResult,
    SourceType,
)

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md"}
SUPPORTED_EXTENSIONS = {".pdf", ".pptx", *SUPPORTED_TEXT_EXTENSIONS, *SUPPORTED_IMAGE_EXTENSIONS}


class IngestionError(ValueError):
    """Raised when an uploaded file is empty, oversized, unsupported, or corrupt."""


@dataclass(frozen=True)
class IngestionConfig:
    """Configuration for file limits, chunking, and scanned-PDF OCR detection."""

    max_file_size_bytes: int = 25 * 1024 * 1024  # 25 MB safety limit
    chunk_size_chars: int = 900
    chunk_overlap_chars: int = 150
    scanned_page_min_chars: int = 25
    scanned_pdf_dpi: int = 200
    preview_max_chars: int = 500


def _infer_default_source_type(ext: str) -> SourceType:
    """Choose a sensible default SourceType from file extension."""
    if ext == ".pdf":
        return SourceType.TEXTBOOK
    if ext == ".pptx":
        return SourceType.SLIDES
    if ext in SUPPORTED_IMAGE_EXTENSIONS:
        return SourceType.HANDWRITTEN_NOTES
    return SourceType.TYPED_NOTES


def _make_chunk_id(
    workspace_id: str, filename: str, page: int, chunk_index: int
) -> str:
    """Generate a deterministic, collision-safe chunk identifier."""
    digest = hashlib.sha1(f"{workspace_id}:{filename}".encode("utf-8")).hexdigest()[:10]
    return f"{workspace_id}-{digest}-p{page}-c{chunk_index}"


def split_text_into_chunks(
    text: str,
    chunk_size: int = 900,
    chunk_overlap: int = 150,
) -> list[str]:
    """Split text into meaningful overlapping chunks along paragraph/sentence boundaries."""
    normalized = re.sub(r"\r\n?", "\n", text).strip()
    if not normalized:
        return []

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    overlap = max(0, min(chunk_overlap, chunk_size // 2))

    if len(normalized) <= chunk_size:
        return [normalized]

    chunks: list[str] = []
    start = 0
    total_len = len(normalized)

    while start < total_len:
        end = min(total_len, start + chunk_size)
        if end < total_len:
            # Prefer breaking cleanly at paragraph, newline, sentence, or space.
            search_start = start + int(chunk_size * 0.5)
            cut = -1
            for delimiter in ("\n\n", "\n", ". ", "? ", "! ", " "):
                pos = normalized.rfind(delimiter, search_start, end)
                if pos != -1:
                    cut = pos + len(delimiter)
                    break
            if cut > start:
                end = cut

        piece = normalized[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= total_len:
            break
        start = max(start + 1, end - overlap)

    return chunks


def _build_chunks_for_pages(
    pages: list[tuple[int, str]],
    workspace_id: str,
    filename: str,
    source_type: SourceType,
    config: IngestionConfig,
) -> list[IngestedChunk]:
    """Chunk page-level text while preserving provenance metadata."""
    all_chunks: list[IngestedChunk] = []
    for page_num, page_text in pages:
        page_pieces = split_text_into_chunks(
            page_text,
            chunk_size=config.chunk_size_chars,
            chunk_overlap=config.chunk_overlap_chars,
        )
        for idx, piece in enumerate(page_pieces):
            metadata = {
                "workspace_id": workspace_id,
                "source_type": source_type.value,
                "filename": filename,
                "page": page_num,
                "chunk_index": idx,
            }
            all_chunks.append(
                IngestedChunk(
                    chunk_id=_make_chunk_id(workspace_id, filename, page_num, idx),
                    workspace_id=workspace_id,
                    text=piece,
                    source_type=source_type,
                    filename=filename,
                    page=page_num,
                    chunk_index=idx,
                    concept_id=None,
                    metadata=metadata,
                )
            )
    return all_chunks


def _extract_pdf_pages(
    file_bytes: bytes,
    config: IngestionConfig,
    vision_client: VisionOCRClient | None,
    allow_env_gemini: bool,
    warnings: list[str],
) -> list[tuple[int, str]]:
    """Extract PDF text page-by-page, running OCR on scanned pages."""
    try:
        doc = pymupdf.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Corrupt or unreadable PDF file: {exc}") from exc

    pages: list[tuple[int, str]] = []
    try:
        if doc.page_count == 0:
            warnings.append("PDF contains 0 pages.")
            return []

        for zero_idx in range(doc.page_count):
            page_num = zero_idx + 1
            page = doc.load_page(zero_idx)
            extracted = (page.get_text("text") or "").strip()

            # If selectable text is nearly absent, treat as a scanned page and OCR it.
            if len(extracted) < config.scanned_page_min_chars:
                pixmap = page.get_pixmap(dpi=config.scanned_pdf_dpi)
                page_png = pixmap.tobytes("png")
                try:
                    ocr_res = run_handwritten_ocr(
                        page_png,
                        vision_client=vision_client,
                        allow_env_gemini=allow_env_gemini,
                    )
                    if not ocr_res.is_empty and len(ocr_res.cleaned_text) > len(extracted):
                        extracted = ocr_res.cleaned_text
                        warnings.append(
                            f"PDF page {page_num} had minimal selectable text and was processed via OCR."
                        )
                    for w in ocr_res.warnings:
                        warnings.append(f"Page {page_num}: {w}")
                except ImagePreprocessingError as exc:
                    warnings.append(f"PDF page {page_num} OCR skipped: {exc}")

            if extracted:
                pages.append((page_num, extracted))
    finally:
        doc.close()

    return pages


def _extract_pptx_slides(file_bytes: bytes, warnings: list[str]) -> list[tuple[int, str]]:
    """Extract PPTX text slide-by-slide (shapes, tables, and speaker notes)."""
    try:
        presentation = Presentation(BytesIO(file_bytes))
    except (PackageNotFoundError, BadZipFile, ValueError, KeyError) as exc:
        raise IngestionError(f"Corrupt or unreadable PPTX file: {exc}") from exc
    except Exception as exc:  # noqa: BLE001
        raise IngestionError(f"Failed to parse PPTX file: {exc}") from exc

    slides: list[tuple[int, str]] = []
    for idx, slide in enumerate(presentation.slides, start=1):
        parts: list[str] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                text = (shape.text_frame.text or "").strip()
                if text:
                    parts.append(text)
            if getattr(shape, "has_table", False):
                for row in shape.table.rows:
                    row_text = " | ".join(
                        cell.text.strip() for cell in row.cells if cell.text.strip()
                    )
                    if row_text:
                        parts.append(row_text)

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes_text = (slide.notes_slide.notes_text_frame.text or "").strip()
            if notes_text:
                parts.append(f"[Speaker Notes] {notes_text}")

        slide_text = "\n".join(parts).strip()
        if slide_text:
            slides.append((idx, slide_text))

    if not slides:
        warnings.append("PPTX file contained no extractable slide text.")
    return slides


def _extract_text_file(file_bytes: bytes, warnings: list[str]) -> list[tuple[int, str]]:
    """Decode plain text or Markdown bytes safely."""
    # Reject obvious binary payloads masquerading as .txt/.md.
    if b"\x00" in file_bytes[:4096]:
        raise IngestionError("Text file appears to contain binary/corrupted data.")

    decoded = ""
    try:
        decoded = file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        try:
            decoded = file_bytes.decode("latin-1")
            warnings.append("Decoded text file using latin-1 fallback instead of UTF-8.")
        except UnicodeDecodeError as exc:
            raise IngestionError(f"Could not decode text file: {exc}") from exc

    cleaned = decoded.strip()
    if not cleaned:
        warnings.append("Text file contains no readable content.")
        return []
    return [(1, cleaned)]


def ingest_file(
    file_bytes: bytes,
    filename: str,
    workspace_id: str,
    source_type: SourceType | None = None,
    config: IngestionConfig | None = None,
    preprocess_config: PreprocessConfig | None = None,
    ocr_config: OCRConfig | None = None,
    vision_client: VisionOCRClient | None = None,
    allow_env_gemini: bool = True,
) -> IngestionResult:
    """Ingest a PDF, PPTX, TXT/MD, or image file into provenance-tagged chunks."""
    cfg = config or IngestionConfig()
    clean_name = os.path.basename(filename or "").strip()
    if not clean_name:
        raise IngestionError("Filename must be provided.")
    if not workspace_id or not workspace_id.strip():
        raise IngestionError("workspace_id must be non-empty.")

    if not file_bytes:
        raise IngestionError(f"Uploaded file '{clean_name}' is empty (0 bytes).")
    if len(file_bytes) > cfg.max_file_size_bytes:
        raise IngestionError(
            f"File '{clean_name}' exceeds maximum allowed size "
            f"({len(file_bytes)} bytes > {cfg.max_file_size_bytes} bytes)."
        )

    ext = os.path.splitext(clean_name)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise IngestionError(
            f"Unsupported file extension '{ext or '(none)'}' for '{clean_name}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    resolved_source_type = source_type or _infer_default_source_type(ext)
    warnings: list[str] = []
    ocr_result: OCRResult | None = None

    if ext == ".pdf":
        pages = _extract_pdf_pages(
            file_bytes=file_bytes,
            config=cfg,
            vision_client=vision_client,
            allow_env_gemini=allow_env_gemini,
            warnings=warnings,
        )
    elif ext == ".pptx":
        pages = _extract_pptx_slides(file_bytes=file_bytes, warnings=warnings)
    elif ext in SUPPORTED_TEXT_EXTENSIONS:
        pages = _extract_text_file(file_bytes=file_bytes, warnings=warnings)
    else:
        # Image path -> preprocess + 2-stage OCR
        try:
            prep_result = preprocess_handwritten_image(
                file_bytes, config=preprocess_config
            )
        except ImagePreprocessingError as exc:
            raise IngestionError(f"Corrupt or unreadable image '{clean_name}': {exc}") from exc

        ocr_result = run_handwritten_ocr(
            image_bytes=file_bytes,
            preprocess_result=prep_result,
            vision_client=vision_client,
            config=ocr_config,
            allow_env_gemini=allow_env_gemini,
        )
        warnings.extend(ocr_result.warnings)
        pages = [(1, ocr_result.cleaned_text)] if not ocr_result.is_empty else []

    chunks = _build_chunks_for_pages(
        pages=pages,
        workspace_id=workspace_id,
        filename=clean_name,
        source_type=resolved_source_type,
        config=cfg,
    )

    combined_text = "\n\n".join(text for _, text in pages).strip()
    preview = combined_text[: cfg.preview_max_chars]
    if len(combined_text) > cfg.preview_max_chars:
        preview = preview.rstrip() + "..."

    if not chunks:
        warnings.append(f"No text chunks could be extracted from '{clean_name}'.")

    return IngestionResult(
        workspace_id=workspace_id,
        filename=clean_name,
        file_type=ext.lstrip("."),
        source_type=resolved_source_type,
        chunks=chunks,
        extracted_preview=preview,
        ocr_result=ocr_result,
        warnings=warnings,
    )
