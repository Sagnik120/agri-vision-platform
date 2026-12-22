"""Task A1: Quality Check Module"""

from __future__ import annotations

import numpy as np

def compute_blur_score(img: np.ndarray) -> float:
    import cv2
    """Computes a blur score based on Laplacian variance (resized max 512px grayscale)."""
    # Resize to max 512px on the longest side for performance
    h, w = img.shape[:2]
    max_dim = max(h, w)
    if max_dim > 512:
        scale = 512.0 / max_dim
        img_resized = cv2.resize(img, (int(w * scale), int(h * scale)))
    else:
        img_resized = img.copy()
        
    # Convert to grayscale if it has 3 channels
    if len(img_resized.shape) == 3:
        gray = cv2.cvtColor(img_resized, cv2.COLOR_BGR2GRAY)
    else:
        gray = img_resized
        
    # Compute Laplacian variance
    var = cv2.Laplacian(gray, cv2.CV_64F).var()
    return float(var)

def compute_exposure_score(img: np.ndarray) -> float:
    import numpy as np
    import cv2
    """Computes fraction of pixels in extreme luminance bins (<10 or >250)."""
    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img
        
    extreme_dark = np.sum(gray < 10)
    extreme_bright = np.sum(gray > 250)
    total_pixels = gray.size
    
    return float(extreme_dark + extreme_bright) / total_pixels

def compute_resolution_score(img: np.ndarray) -> bool:
    h, w = img.shape[:2]
    return h >= 50 and w >= 50

def compute_contrast_score(img: np.ndarray) -> float:
    import numpy as np
    import cv2
    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img
    return float(np.std(gray))

def compute_luminance(img: np.ndarray) -> float:
    import cv2
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    return float(gray.mean())


def compute_gradient_anisotropy(img: np.ndarray) -> float:
    """min/max of horizontal vs vertical gradient energy. ~1 = isotropic; near 0 = one direction smeared
    (typical of hand-shake motion blur, which Laplacian variance alone misses: measured 11% catch rate)."""
    import cv2
    import numpy as np
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if len(img.shape) == 3 else img
    h, w = gray.shape[:2]
    if max(h, w) > 512:
        s = 512.0 / max(h, w)
        gray = cv2.resize(gray, (int(w * s), int(h * s)))
    g = gray.astype(np.float32)
    ex = float((cv2.Sobel(g, cv2.CV_32F, 1, 0) ** 2).mean())
    ey = float((cv2.Sobel(g, cv2.CV_32F, 0, 1) ** 2).mean())
    return min(ex, ey) / max(ex, ey, 1e-6)


# Thresholds tuned on the even half of the PlantVillage eval set, reported on the odd half (eval/quality_eval.py).
DARK_MEAN_LUMA = 40.0       # clean photos: >= ~81; 0.12x under-exposed: <= ~24
BRIGHT_MEAN_LUMA = 225.0
BRIGHT_CLIP_FRACTION = 0.5
MOTION_ANISOTROPY_WARN = 0.25   # soft signal -> "warn" (escalate, never answer confidently offline)


def compute_quality(img: np.ndarray) -> dict:
    """
    Computes overall image quality.
    Returns: {"quality_score": float, "quality_flag": "ok"|"warn"|"reject", "reasons": [str,...]}

    Exposure is judged on mean luminance + highlight clipping, NOT on the share of near-black pixels:
    leaves photographed on dark cloth/soil have >40% near-black background yet are perfectly usable
    (the old rule rejected them).
    """
    import numpy as np

    blur_raw = compute_blur_score(img)
    res_ok = compute_resolution_score(img)
    contrast_raw = compute_contrast_score(img)
    luma = compute_luminance(img)
    gray = img if len(img.shape) == 2 else img.mean(axis=2)
    bright_frac = float(np.mean(gray > 250))
    aniso = compute_gradient_anisotropy(img)

    blur_norm = min(1.0, blur_raw / 150.0)
    if luma < 60:
        exposure_norm = max(0.0, (luma - 20) / 40)
    elif luma > 200:
        exposure_norm = max(0.0, (245 - luma) / 45)
    else:
        exposure_norm = 1.0
    exposure_norm = min(exposure_norm, max(0.0, 1.0 - bright_frac / BRIGHT_CLIP_FRACTION))
    quality_score = 0.6 * blur_norm + 0.4 * exposure_norm

    too_dark = luma < DARK_MEAN_LUMA
    too_bright = luma > BRIGHT_MEAN_LUMA or bright_frac > BRIGHT_CLIP_FRACTION
    reasons = []
    if blur_norm < 0.4:
        reasons.append("Image is too blurry.")
    if too_dark or too_bright:
        reasons.append("Image is poorly exposed (too dark or too bright).")
    if not res_ok:
        reasons.append("Image resolution is too low (< 50px).")
    if contrast_raw < 5.0:
        reasons.append("Image contrast is too low.")
    motion = aniso < MOTION_ANISOTROPY_WARN and blur_norm < 1.0
    if motion:
        reasons.append("Image may be blurred by hand movement.")

    if blur_norm < 0.2 or too_dark or too_bright or not res_ok or contrast_raw < 5.0:
        flag = "reject"
    elif quality_score < 0.6 or blur_norm < 0.5 or exposure_norm < 0.5 or motion:
        flag = "warn"
    else:
        flag = "ok"

    return {
        "quality_score": float(quality_score),
        "quality_flag": flag,
        "reasons": reasons,
        "metrics": {"blur_var": round(blur_raw, 1), "mean_luma": round(luma, 1), "bright_clip": round(bright_frac, 4),
                    "contrast": round(contrast_raw, 1), "anisotropy": round(aniso, 3)},
    }
