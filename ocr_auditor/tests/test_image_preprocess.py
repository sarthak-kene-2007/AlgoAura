"""Unit tests for ocr_auditor.image_preprocess."""

from io import BytesIO

import cv2
import numpy as np
import pytest
from PIL import Image, ImageDraw

from ocr_auditor.image_preprocess import (
    ImagePreprocessingError,
    PreprocessConfig,
    preprocess_handwritten_image,
)


def _make_sample_note_png(width: int = 800, height: int = 600) -> bytes:
    """Create a synthetic crisp white-paper image with dark text-like strokes."""
    canvas = np.full((height, width, 3), 245, dtype=np.uint8)
    cv2.putText(
        canvas,
        "Backpropagation: dL/dw = dL/dy * dy/dw",
        (40, 140),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (20, 20, 20),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        canvas,
        "Chain Rule links partial derivatives",
        (40, 240),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9,
        (20, 20, 20),
        2,
        cv2.LINE_AA,
    )
    ok, encoded = cv2.imencode(".png", canvas)
    assert ok
    return encoded.tobytes()


def test_preprocess_normal_note_image():
    raw_bytes = _make_sample_note_png()
    result = preprocess_handwritten_image(raw_bytes)

    assert result.width == 800
    assert result.height == 600
    assert not result.is_blank
    assert not result.is_blurry
    assert result.blur_score > 60.0
    assert result.processed_image_bytes.startswith(b"\x89PNG")


def test_preprocess_fixes_exif_orientation():
    # Create a 400x700 image with EXIF Orientation=6 (Rotate 90 CW / 270 CCW).
    img = Image.new("RGB", (400, 700), color=(250, 250, 250))
    draw = ImageDraw.Draw(img)
    draw.text((40, 100), "Chain Rule", fill=(10, 10, 10))
    exif = Image.Exif()
    exif[274] = 6  # Orientation tag: 6 = 90 degrees CW needed -> swaps 400x700 to 700x400

    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())

    result = preprocess_handwritten_image(buf.getvalue())
    assert result.width == 700
    assert result.height == 400


def test_preprocess_downscales_oversized_image():
    raw_bytes = _make_sample_note_png(width=3000, height=1500)
    cfg = PreprocessConfig(max_dimension=1500)
    result = preprocess_handwritten_image(raw_bytes, config=cfg)

    assert result.width == 1500
    assert result.height == 750


def test_preprocess_warns_on_low_resolution_without_rejecting():
    raw_bytes = _make_sample_note_png(width=250, height=200)
    result = preprocess_handwritten_image(raw_bytes)

    assert result.width == 250
    assert any("Low image resolution" in w for w in result.warnings)


def test_preprocess_detects_blurry_image_with_warning():
    raw_bytes = _make_sample_note_png()
    arr = cv2.imdecode(np.frombuffer(raw_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    blurred = cv2.GaussianBlur(arr, (25, 25), 10)
    ok, encoded = cv2.imencode(".png", blurred)
    assert ok

    result = preprocess_handwritten_image(encoded.tobytes())
    assert result.is_blurry is True
    assert any("blurry" in w.lower() for w in result.warnings)
    assert len(result.processed_image_bytes) > 0


def test_preprocess_detects_blank_image_with_warning():
    blank = np.full((500, 500, 3), 255, dtype=np.uint8)
    ok, encoded = cv2.imencode(".png", blank)
    assert ok

    result = preprocess_handwritten_image(encoded.tobytes())
    assert result.is_blank is True
    assert any("blank" in w.lower() for w in result.warnings)


def test_preprocess_raises_clear_error_on_empty_or_corrupt_bytes():
    with pytest.raises(ImagePreprocessingError, match="empty"):
        preprocess_handwritten_image(b"")

    with pytest.raises(ImagePreprocessingError, match="corrupted|valid image"):
        preprocess_handwritten_image(b"not-a-real-image-file")
