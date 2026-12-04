"""Handwritten note image preprocessing and quality diagnostics (Pillow + OpenCV).

Prepares smartphone photos of handwritten notes for OCR by fixing orientation,
normalizing size, detecting blur/blank pages, removing paper noise, boosting
contrast, deskewing tilted text lines, and applying adaptive thresholding.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from ocr_auditor.schemas import PreprocessResult


class ImagePreprocessingError(ValueError):
    """Raised with a clear reason when image bytes cannot be decoded."""


@dataclass(frozen=True)
class PreprocessConfig:
    """Tunable parameters for handwritten note image preprocessing."""

    max_dimension: int = 2200
    min_recommended_width: int = 400
    min_recommended_height: int = 400
    blur_threshold: float = 60.0
    blank_std_threshold: float = 5.0
    min_ink_ratio: float = 0.0002
    max_skew_degrees: float = 15.0
    min_skew_degrees: float = 0.5
    adaptive_block_size: int = 31
    adaptive_c: int = 11


def _decode_with_exif_fix(image_bytes: bytes) -> Image.Image:
    """Decode raw bytes with Pillow and apply EXIF orientation tags."""
    if not image_bytes:
        raise ImagePreprocessingError(
            "Image cannot be processed because the uploaded file is empty (0 bytes)."
        )

    try:
        with Image.open(BytesIO(image_bytes)) as img:
            # Apply phone camera rotation metadata before converting to RGB.
            oriented = ImageOps.exif_transpose(img)
            return oriented.convert("RGB")
    except UnidentifiedImageError as exc:
        raise ImagePreprocessingError(
            "Image cannot be processed because the file is corrupted or not a valid image format."
        ) from exc
    except OSError as exc:
        raise ImagePreprocessingError(
            f"Image cannot be processed because decoding failed: {exc}"
        ) from exc


def _resize_image(
    rgb_array: np.ndarray, config: PreprocessConfig, warnings: list[str]
) -> np.ndarray:
    """Resize oversized images down for speed and warn if resolution is very low."""
    height, width = rgb_array.shape[:2]

    if width < config.min_recommended_width or height < config.min_recommended_height:
        warnings.append(
            f"Low image resolution ({width}x{height}px); OCR accuracy may be reduced."
        )

    longest_side = max(width, height)
    if longest_side > config.max_dimension:
        scale = config.max_dimension / float(longest_side)
        new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
        return cv2.resize(rgb_array, new_size, interpolation=cv2.INTER_AREA)

    return rgb_array


def _compute_blur_score(gray: np.ndarray) -> float:
    """Estimate image sharpness using variance of the Laplacian operator."""
    laplacian = cv2.Laplacian(gray, cv2.CV_64F)
    return float(laplacian.var())


def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate small tilt angle (in degrees) of handwritten lines."""
    # Invert using Otsu threshold so ink pixels become foreground (> 0).
    _, binary_inv = cv2.threshold(
        gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    coords = np.column_stack(np.where(binary_inv > 0))
    if len(coords) < 50:
        return 0.0

    # minAreaRect expects (x, y) order rather than (row, col).
    points = coords[:, ::-1].astype(np.float32)
    angle = cv2.minAreaRect(points)[-1]

    # OpenCV returns angles in [-90, 0) or [0, 90] depending on box orientation.
    if angle < -45:
        angle = 90.0 + angle
    elif angle > 45:
        angle = angle - 90.0
    return float(angle)


def _rotate_image(gray: np.ndarray, angle_degrees: float) -> np.ndarray:
    """Rotate grayscale image around its center while filling borders with white."""
    height, width = gray.shape[:2]
    center = (width / 2.0, height / 2.0)
    matrix = cv2.getRotationMatrix2D(center, angle_degrees, 1.0)
    return cv2.warpAffine(
        gray,
        matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=255,
    )


def _encode_png(image: np.ndarray) -> bytes:
    """Encode an OpenCV grayscale/binary array as PNG bytes."""
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise ImagePreprocessingError("Failed to encode preprocessed image as PNG.")
    return encoded.tobytes()


def preprocess_handwritten_image(
    image_bytes: bytes,
    config: PreprocessConfig | None = None,
) -> PreprocessResult:
    """Preprocess a handwritten note image and return quality diagnostics.

    Steps:
        1. Decode image and fix EXIF orientation.
        2. Resize oversized images while flagging very small images.
        3. Convert to grayscale and measure blur and blankness before thresholding.
        4. Denoise, enhance local contrast (CLAHE), deskew small tilt, and apply
           adaptive thresholding.

    Valid images that are blurry, dark, or blank are NOT rejected; instead they
    are processed and returned with explanatory warnings.
    """
    cfg = config or PreprocessConfig()
    warnings: list[str] = []

    pil_rgb = _decode_with_exif_fix(image_bytes)
    rgb_array = np.array(pil_rgb)
    rgb_array = _resize_image(rgb_array, cfg, warnings)

    height, width = rgb_array.shape[:2]
    gray = cv2.cvtColor(rgb_array, cv2.COLOR_RGB2GRAY)

    # Measure sharpness and pixel variance before thresholding modifies edges.
    blur_score = _compute_blur_score(gray)
    is_blurry = blur_score < cfg.blur_threshold
    if is_blurry:
        warnings.append(
            f"Image appears blurry (sharpness score {blur_score:.1f} < {cfg.blur_threshold:.1f})."
        )

    gray_std = float(np.std(gray))
    is_blank = gray_std < cfg.blank_std_threshold
    if is_blank:
        warnings.append(
            f"Image appears blank or nearly uniform (pixel std {gray_std:.2f} < {cfg.blank_std_threshold:.2f})."
        )

    # Remove paper grain/sensor noise while preserving pen strokes.
    denoised = cv2.fastNlMeansDenoising(
        gray, None, h=10, templateWindowSize=7, searchWindowSize=21
    )

    # Boost local contrast so faint pencil/pen strokes stand out on shadowed paper.
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(denoised)

    # Correct modest camera tilt without accidentally rotating diagrams by 90 degrees.
    if not is_blank:
        skew_angle = _estimate_skew_angle(enhanced)
        if cfg.min_skew_degrees <= abs(skew_angle) <= cfg.max_skew_degrees:
            enhanced = _rotate_image(enhanced, skew_angle)

    # Adaptive thresholding handles uneven phone-flash or desk-lamp lighting.
    block_size = cfg.adaptive_block_size if cfg.adaptive_block_size % 2 == 1 else cfg.adaptive_block_size + 1
    thresholded = cv2.adaptiveThreshold(
        enhanced,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        block_size,
        cfg.adaptive_c,
    )

    # Secondary blank check: ensure some dark ink pixels remain after thresholding.
    ink_ratio = float(np.mean(thresholded == 0))
    if not is_blank and ink_ratio < cfg.min_ink_ratio:
        is_blank = True
        warnings.append(
            "Very little handwriting/ink detected after contrast normalization; page may be blank."
        )

    return PreprocessResult(
        processed_image_bytes=_encode_png(thresholded),
        width=width,
        height=height,
        blur_score=round(blur_score, 2),
        is_blurry=is_blurry,
        is_blank=is_blank,
        warnings=warnings,
    )
