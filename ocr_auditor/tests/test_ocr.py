"""Unit tests for ocr_auditor.ocr."""

from io import BytesIO

import numpy as np
from PIL import Image, ImageDraw

from ocr_auditor.ocr import OCRConfig, run_handwritten_ocr
from ocr_auditor.schemas import PreprocessResult


class FakeVisionClient:
    """Deterministic mock VisionOCRClient for offline testing."""

    def __init__(self, text: str = "", latex: list[str] | None = None, fail: bool = False):
        self.text = text
        self.latex = latex or []
        self.fail = fail
        self.called = False
        self.received_hint = ""

    def extract_handwriting(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        tesseract_hint: str = "",
    ):
        self.called = True
        self.received_hint = tesseract_hint
        if self.fail:
            raise RuntimeError("Simulated API outage")
        return {
            "cleaned_text": self.text,
            "latex_expressions": self.latex,
            "warnings": [],
        }


def _make_clear_printed_note_bytes(text: str = "Gradient Descent minimizes loss") -> bytes:
    """Render high-contrast text onto a white PNG so real Tesseract can read it."""
    img = Image.new("RGB", (900, 220), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((40, 80), text, fill=(0, 0, 0))
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_ocr_reads_clear_text_with_real_tesseract():
    img_bytes = _make_clear_printed_note_bytes("Chain Rule and Backpropagation")
    result = run_handwritten_ocr(img_bytes, allow_env_gemini=False)

    assert not result.is_empty
    assert result.engine_used == "tesseract"
    assert result.confidence_score > 0.0
    assert "Chain" in result.cleaned_text or "Backpropagation" in result.cleaned_text


def test_ocr_uses_vision_fallback_when_tesseract_confidence_is_low(monkeypatch):
    # Force low confidence from Stage 1 Tesseract to verify Vision fallback path.
    monkeypatch.setattr(
        "ocr_auditor.ocr._run_tesseract",
        lambda *_args, **_kwargs: ("Chn Rle $dL/dw$", 32.0, []),
    )
    img_bytes = _make_clear_printed_note_bytes("placeholder")
    prep = PreprocessResult(
        processed_image_bytes=img_bytes,
        width=900,
        height=220,
        blur_score=120.0,
        is_blurry=False,
        is_blank=False,
    )
    fake_vision = FakeVisionClient(
        text="Chain Rule: $\\frac{dL}{dw} = \\frac{dL}{dy} \\cdot \\frac{dy}{dw}$",
        latex=["\\frac{dL}{dw} = \\frac{dL}{dy} \\cdot \\frac{dy}{dw}"],
    )

    result = run_handwritten_ocr(
        img_bytes,
        preprocess_result=prep,
        vision_client=fake_vision,
        config=OCRConfig(confidence_threshold=65.0),
    )

    assert fake_vision.called is True
    assert result.engine_used == "hybrid"
    assert result.confidence_score == 32.0
    assert "Chain Rule" in result.cleaned_text
    assert result.latex_expressions == [
        "\\frac{dL}{dw} = \\frac{dL}{dy} \\cdot \\frac{dy}{dw}"
    ]


def test_ocr_gracefully_handles_missing_gemini_credentials(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(
        "ocr_auditor.ocr._run_tesseract",
        lambda *_args, **_kwargs: ("Partial text only", 40.0, []),
    )
    img_bytes = _make_clear_printed_note_bytes("placeholder")
    prep = PreprocessResult(
        processed_image_bytes=img_bytes,
        width=900,
        height=220,
        blur_score=120.0,
        is_blurry=False,
        is_blank=False,
    )

    result = run_handwritten_ocr(
        img_bytes,
        preprocess_result=prep,
        allow_env_gemini=True,
    )

    assert not result.is_empty
    assert result.engine_used == "tesseract"
    assert result.cleaned_text == "Partial text only"
    assert any("GEMINI_API_KEY" in w for w in result.warnings)


def test_ocr_handles_vision_api_failure_without_crashing(monkeypatch):
    monkeypatch.setattr(
        "ocr_auditor.ocr._run_tesseract",
        lambda *_args, **_kwargs: ("Fallback local text", 45.0, []),
    )
    img_bytes = _make_clear_printed_note_bytes("placeholder")
    prep = PreprocessResult(
        processed_image_bytes=img_bytes,
        width=900,
        height=220,
        blur_score=120.0,
        is_blurry=False,
        is_blank=False,
    )
    failing_vision = FakeVisionClient(fail=True)

    result = run_handwritten_ocr(
        img_bytes,
        preprocess_result=prep,
        vision_client=failing_vision,
    )

    assert failing_vision.called is True
    assert result.cleaned_text == "Fallback local text"
    assert any("failed" in w.lower() for w in result.warnings)


def test_ocr_skips_blank_image_without_inventing_text():
    blank = Image.fromarray(np.full((300, 300, 3), 255, dtype=np.uint8))
    buf = BytesIO()
    blank.save(buf, format="PNG")

    result = run_handwritten_ocr(buf.getvalue(), allow_env_gemini=False)
    assert result.is_empty is True
    assert result.cleaned_text == ""
    assert result.engine_used == "none"
    assert any("blank" in w.lower() for w in result.warnings)


def test_ocr_handles_unreadable_empty_output(monkeypatch):
    monkeypatch.setattr(
        "ocr_auditor.ocr._run_tesseract",
        lambda *_args, **_kwargs: ("", 0.0, []),
    )
    img_bytes = _make_clear_printed_note_bytes("placeholder")
    prep = PreprocessResult(
        processed_image_bytes=img_bytes,
        width=900,
        height=220,
        blur_score=120.0,
        is_blurry=False,
        is_blank=False,
    )

    result = run_handwritten_ocr(
        img_bytes,
        preprocess_result=prep,
        vision_client=FakeVisionClient(text=""),
    )

    assert result.is_empty is True
    assert result.cleaned_text == ""
    assert any("no legible text" in w.lower() for w in result.warnings)
