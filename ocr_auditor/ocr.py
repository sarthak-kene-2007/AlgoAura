"""2-stage handwritten OCR pipeline: local Tesseract + optional Gemini Vision fallback.

Stage 1 runs local Tesseract OCR on the preprocessed image and computes word-level
confidence. Stage 2 optionally invokes Gemini Vision when confidence is low, the
image was flagged as blurry, or local OCR produced too little/noisy text.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from dataclasses import dataclass
from io import BytesIO
from typing import Any

import pytesseract
from dotenv import load_dotenv
from PIL import Image
from pytesseract import Output, TesseractError, TesseractNotFoundError

from ocr_auditor.image_preprocess import preprocess_handwritten_image
from ocr_auditor.interfaces import VisionOCRClient
from ocr_auditor.schemas import OCRResult, PreprocessResult


@dataclass(frozen=True)
class OCRConfig:
    """Configuration thresholds controlling OCR cleanup and Vision fallback."""

    confidence_threshold: float = 65.0
    min_chars_before_fallback: int = 15
    tesseract_psm: int = 6  # Assume a single uniform block of handwritten text.
    language: str = "eng"


def _ensure_tesseract_binary() -> None:
    """Locate the Tesseract CLI binary across PATH, env override, and OS-specific install paths."""
    env_cmd = os.getenv("TESSERACT_CMD", "").strip()
    if env_cmd and os.path.isfile(env_cmd):
        pytesseract.pytesseract.tesseract_cmd = env_cmd
        return
    if shutil.which("tesseract"):
        return
    candidates = [
        "/opt/homebrew/bin/tesseract",
        "/usr/local/bin/tesseract",
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    local_app_data = os.getenv("LOCALAPPDATA", "").strip()
    if local_app_data:
        candidates.append(
            os.path.join(local_app_data, "Programs", "Tesseract-OCR", "tesseract.exe")
        )
    for candidate in candidates:
        if os.path.isfile(candidate):
            pytesseract.pytesseract.tesseract_cmd = candidate
            return


def _clean_ocr_text(raw_text: str) -> str:
    """Normalize whitespace and stray OCR artifacts while preserving math lines."""
    if not raw_text:
        return ""

    # Normalize line endings and collapse excessive blank lines.
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw_text.splitlines()]
    cleaned_lines: list[str] = []
    previous_blank = False
    for line in lines:
        if not line:
            if not previous_blank and cleaned_lines:
                cleaned_lines.append("")
            previous_blank = True
            continue
        # Remove isolated single non-alphanumeric noise tokens on their own line.
        if len(line) == 1 and not line.isalnum():
            continue
        cleaned_lines.append(line)
        previous_blank = False

    return "\n".join(cleaned_lines).strip()


def _extract_latex_expressions(text: str) -> list[str]:
    """Extract cautious inline/block LaTeX math expressions from text."""
    if not text:
        return []

    block_matches = re.findall(r"\$\$(.+?)\$\$", text, flags=re.DOTALL)
    # Remove $$...$$ spans before matching single $...$ spans.
    without_blocks = re.sub(r"\$\$.+?\$\$", " ", text, flags=re.DOTALL)
    inline_matches = re.findall(r"\$([^$\n]+?)\$", without_blocks)

    expressions: list[str] = []
    seen: set[str] = set()
    for expr in [*block_matches, *inline_matches]:
        normalized = expr.strip()
        if normalized and normalized not in seen:
            seen.add(normalized)
            expressions.append(normalized)
    return expressions


def _looks_noisy(text: str) -> bool:
    """Heuristic check for garbled OCR output (e.g., mostly punctuation symbols)."""
    compact = re.sub(r"\s+", "", text)
    if not compact:
        return True
    alnum_count = sum(1 for ch in compact if ch.isalnum())
    return (alnum_count / len(compact)) < 0.45


def _run_tesseract(
    image_bytes: bytes, config: OCRConfig
) -> tuple[str, float, list[str]]:
    """Run Tesseract OCR and return (raw_text, mean_confidence, warnings)."""
    _ensure_tesseract_binary()
    warnings: list[str] = []

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            tess_config = f"--psm {config.tesseract_psm}"
            data = pytesseract.image_to_data(
                img,
                lang=config.language,
                config=tess_config,
                output_type=Output.DICT,
            )
            raw_text = pytesseract.image_to_string(
                img,
                lang=config.language,
                config=tess_config,
            )
    except TesseractNotFoundError:
        warnings.append(
            "Tesseract binary not found on system PATH; local OCR could not run."
        )
        return "", 0.0, warnings
    except (TesseractError, OSError) as exc:
        warnings.append(f"Tesseract OCR failed: {exc}")
        return "", 0.0, warnings

    confidences: list[float] = []
    tokens = data.get("text", [])
    raw_confs = data.get("conf", [])
    for token, conf in zip(tokens, raw_confs):
        if not str(token).strip():
            continue
        try:
            numeric_conf = float(conf)
        except (TypeError, ValueError):
            continue
        if numeric_conf >= 0:
            confidences.append(numeric_conf)

    mean_conf = sum(confidences) / len(confidences) if confidences else 0.0
    return raw_text.strip(), round(mean_conf, 2), warnings


class GeminiVisionOCRClient:
    """Optional Gemini Vision client implementing VisionOCRClient.

    Reads credentials exclusively from environment variables (`GEMINI_API_KEY`,
    `GEMINI_MODEL`). Returns cleanly when unavailable.
    """

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY must be non-empty.")
        self.api_key = api_key.strip()
        self.model = model

    @classmethod
    def from_env(cls) -> GeminiVisionOCRClient | None:
        """Build client from environment variables, or return None if unconfigured."""
        load_dotenv(override=False)
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        return cls(api_key=api_key, model=model)

    def extract_handwriting(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        tesseract_hint: str = "",
    ) -> dict[str, Any]:
        """Use Gemini multimodal Vision to transcribe handwriting and formulas."""
        from google import genai
        from google.genai import types

        prompt = (
            "You are transcribing a student's handwritten study notes.\n"
            "Rules:\n"
            "1. Transcribe ONLY what is actually visible and legible in the image.\n"
            "2. NEVER invent, autocomplete, or guess unreadable words; mark unclear parts as [illegible].\n"
            "3. Preserve math formulas cautiously using LaTeX ($...$ for inline, $$...$$ for block).\n"
            "4. Return strict JSON with keys: "
            '{"cleaned_text": string, "latex_expressions": [string], "warnings": [string]}.\n'
        )
        if tesseract_hint.strip():
            prompt += f"\nOptional noisy Stage-1 Tesseract hint:\n{tesseract_hint[:1500]}"

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=[
                prompt,
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        payload = json.loads(response.text or "{}")
        return {
            "cleaned_text": str(payload.get("cleaned_text", "")).strip(),
            "latex_expressions": list(payload.get("latex_expressions", [])),
            "warnings": list(payload.get("warnings", [])),
        }


def run_handwritten_ocr(
    image_bytes: bytes,
    preprocess_result: PreprocessResult | None = None,
    vision_client: VisionOCRClient | None = None,
    config: OCRConfig | None = None,
    allow_env_gemini: bool = True,
) -> OCRResult:
    """Run 2-stage OCR on a handwritten note image.

    Args:
        image_bytes: Original image bytes (passed to Vision fallback if needed).
        preprocess_result: Optional output from `preprocess_handwritten_image`.
            If omitted, preprocessing runs automatically.
        vision_client: Optional injected VisionOCRClient (useful for testing).
        config: Optional OCRConfig thresholds.
        allow_env_gemini: When True and `vision_client` is None, checks
            `GEMINI_API_KEY` in environment variables for optional fallback.
    """
    cfg = config or OCRConfig()
    prep = preprocess_result or preprocess_handwritten_image(image_bytes)
    warnings = list(prep.warnings)

    # Blank images should not produce hallucinated text.
    if prep.is_blank:
        warnings.append("Skipping OCR extraction because the image appears blank.")
        return OCRResult(
            raw_text="",
            cleaned_text="",
            latex_expressions=[],
            confidence_score=0.0,
            engine_used="none",
            is_empty=True,
            warnings=warnings,
        )

    raw_text, confidence, tess_warnings = _run_tesseract(
        prep.processed_image_bytes, cfg
    )
    warnings.extend(tess_warnings)
    cleaned_tesseract = _clean_ocr_text(raw_text)

    needs_fallback = (
        not cleaned_tesseract
        or prep.is_blurry
        or confidence < cfg.confidence_threshold
        or len(cleaned_tesseract) < cfg.min_chars_before_fallback
        or _looks_noisy(cleaned_tesseract)
    )

    active_vision = vision_client
    if needs_fallback and active_vision is None and allow_env_gemini:
        active_vision = GeminiVisionOCRClient.from_env()
        if active_vision is None:
            warnings.append(
                "Tesseract confidence was low and GEMINI_API_KEY is not configured; using local Tesseract output only."
            )

    if needs_fallback and active_vision is not None:
        try:
            # Prefer original bytes for Vision LLM so color/gray shading isn't lost,
            # falling back to preprocessed PNG if original bytes are empty.
            vision_input = image_bytes or prep.processed_image_bytes
            vision_mime = "image/png" if vision_input.startswith(b"\x89PNG") else "image/jpeg"
            vision_output = active_vision.extract_handwriting(
                image_bytes=vision_input,
                mime_type=vision_mime,
                tesseract_hint=cleaned_tesseract,
            )
            vision_text = _clean_ocr_text(str(vision_output.get("cleaned_text", "")))
            vision_warnings = [str(w) for w in vision_output.get("warnings", []) if w]
            warnings.extend(vision_warnings)

            if vision_text:
                latex = list(vision_output.get("latex_expressions", []))
                if not latex:
                    latex = _extract_latex_expressions(vision_text)
                engine = "hybrid" if cleaned_tesseract else "vision_llm"
                return OCRResult(
                    raw_text=raw_text,
                    cleaned_text=vision_text,
                    latex_expressions=latex,
                    confidence_score=confidence,
                    engine_used=engine,
                    is_empty=False,
                    warnings=warnings,
                )
            warnings.append("Gemini Vision fallback returned no legible text.")
        except Exception as exc:  # noqa: BLE001 - graceful fallback required
            warnings.append(
                f"Gemini Vision fallback failed ({exc}); keeping local Tesseract result."
            )

    if not cleaned_tesseract:
        warnings.append("No legible text could be extracted from the image.")
        return OCRResult(
            raw_text=raw_text,
            cleaned_text="",
            latex_expressions=[],
            confidence_score=confidence,
            engine_used="tesseract" if raw_text else "none",
            is_empty=True,
            warnings=warnings,
        )

    return OCRResult(
        raw_text=raw_text,
        cleaned_text=cleaned_tesseract,
        latex_expressions=_extract_latex_expressions(cleaned_tesseract),
        confidence_score=confidence,
        engine_used="tesseract",
        is_empty=False,
        warnings=warnings,
    )
