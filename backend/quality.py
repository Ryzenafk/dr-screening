"""Cheap checks that run around the models. Numpy only, so they can be tested without PyTorch.

assess_photo:        is this photo plausibly a colour retina (fundus) photo?
uncertainty_reasons: do the two models disagree, or is the top class weak?

The thresholds are starting values. Calibrate them with tools/evaluate_external.py before relying on them.
"""
import os

import numpy as np


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError:
        return default


def photo_check_enabled() -> bool:
    return os.getenv("PHOTO_CHECK", "on").lower() != "off"


def _small(rgb: np.ndarray, target: int = 256) -> np.ndarray:
    step = max(1, max(rgb.shape[:2]) // target)
    return rgb[::step, ::step].astype(np.float32)


def assess_photo(rgb: np.ndarray) -> dict:
    """Return {'retina_like': bool, 'reasons': [...], ...measurements} for an RGB uint8 array.

    A colour retina photo is usually a bright orange-red disc on a black background (or fills the frame with a
    strong red-orange tint). Documents, screenshots, faces, landscapes and plain objects fail one or more tests.
    """
    s = _small(rgb)
    gray = s.mean(axis=2)
    fg = gray > 20.0                       # not black border
    out = {"retina_like": False, "reasons": [], "fg_fraction": float(fg.mean())}
    if fg.sum() < 0.10 * fg.size:
        out["reasons"].append("almost_black")
        return out
    ys, xs = np.nonzero(fg)
    box_h, box_w = ys.max() - ys.min() + 1, xs.max() - xs.min() + 1
    fill = float(fg.sum()) / float(box_h * box_w)
    aspect = box_w / float(box_h)
    r, g, b = (float(s[..., i][fg].mean()) for i in range(3))
    rg, gb = r / (g + 1e-6), g / (b + 1e-6)
    spread = float(gray[fg].std())
    out.update(fill=round(fill, 3), aspect=round(aspect, 3), rg=round(rg, 3), gb=round(gb, 3), spread=round(spread, 2))

    reasons = out["reasons"]
    if spread < 8.0:
        reasons.append("flat_image")
    if not (rg >= 1.2 and r > 1.8 * b):
        reasons.append("not_red_dominant")
    disc = 0.55 <= fill <= 0.92 and 0.7 <= aspect <= 1.6
    frame_filled = fill > 0.93
    if not disc and not (frame_filled and rg >= 1.35 and gb >= 1.5):
        reasons.append("not_circular")
    out["retina_like"] = not reasons
    return out


def disagreement(p_a, p_b) -> float:
    """Total variation distance between the two models' class probabilities (0 = identical, 1 = opposite)."""
    return float(0.5 * np.abs(np.asarray(p_a, dtype=float) - np.asarray(p_b, dtype=float)).sum())


def uncertainty_reasons(p_a, p_b, probs) -> list:
    reasons = []
    if disagreement(p_a, p_b) > _float_env("MODEL_DISAGREEMENT_MAX", 0.5):
        reasons.append("models_disagree")
    if float(np.max(probs)) < _float_env("MIN_TOP_PROBABILITY", 0.45):
        reasons.append("low_confidence")
    return reasons
