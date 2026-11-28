"""Metric helpers for tools/evaluate_external.py. Numpy only, so they can be tested without PyTorch."""
import math

import numpy as np


def wilson_ci(k: int, n: int, z: float = 1.96):
    """95% Wilson score interval for a proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def referable_metrics(labels, ref_prob, threshold: float) -> dict:
    """Referable DR means grade 2 (Moderate) or higher. ref_prob is P(Moderate)+P(Severe)+P(Proliferative)."""
    truth = np.asarray(labels) >= 2
    pred = np.asarray(ref_prob) >= threshold
    tp, fn = int((truth & pred).sum()), int((truth & ~pred).sum())
    tn, fp = int((~truth & ~pred).sum()), int((~truth & pred).sum())
    return {
        "threshold": threshold, "tp": tp, "fn": fn, "tn": tn, "fp": fp,
        "sensitivity": tp / max(1, tp + fn), "specificity": tn / max(1, tn + fp),
        "sens_ci": wilson_ci(tp, tp + fn), "spec_ci": wilson_ci(tn, tn + fp),
    }


def quadratic_kappa(y_true, y_pred, n_classes: int = 5) -> float:
    y_true, y_pred = np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int)
    obs = np.zeros((n_classes, n_classes))
    for a, b in zip(y_true, y_pred):
        obs[a, b] += 1
    idx = np.arange(n_classes)
    weights = (idx[:, None] - idx[None, :]) ** 2 / float((n_classes - 1) ** 2)
    expected = np.outer(obs.sum(axis=1), obs.sum(axis=0)) / max(1.0, obs.sum())
    denom = (weights * expected).sum()
    return 1.0 if denom == 0 else float(1 - (weights * obs).sum() / denom)


def bootstrap_ci(metric, y_true, y_pred, n_boot: int = 1000, seed: int = 0):
    """95% percentile bootstrap interval for metric(y_true, y_pred)."""
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y_true), len(y_true))
        vals.append(metric(y_true[i], y_pred[i]))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))
