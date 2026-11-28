import numpy as np

from eval_utils import bootstrap_ci, quadratic_kappa, referable_metrics, wilson_ci
from evaluate_external import build_report


def test_wilson_interval_for_297_of_298():
    lo, hi = wilson_ci(297, 298)
    assert 0.98 < lo < 0.99 and hi > 0.999


def test_referable_counts():
    m = referable_metrics([0, 1, 2, 3, 4, 0], [0.0, 0.05, 0.2, 0.0, 0.9, 0.3], 0.1)
    assert (m["tp"], m["fn"], m["tn"], m["fp"]) == (2, 1, 2, 1)


def test_kappa_perfect_and_bad():
    assert quadratic_kappa([0, 1, 2, 3, 4], [0, 1, 2, 3, 4]) == 1.0
    assert quadratic_kappa([0, 0, 4, 4], [4, 4, 0, 0]) < 0
    lo, hi = bootstrap_ci(quadratic_kappa, [0, 1, 2, 3, 4] * 20, [0, 1, 2, 3, 4] * 20, n_boot=50)
    assert lo <= hi <= 1.0


def test_report_on_synthetic_rows():
    rng = np.random.default_rng(1)
    rows = []
    for label in [0, 1, 2, 3, 4] * 20:
        p = np.full(5, 0.02)
        p[label] = 0.92
        rows.append({"label": label, "probs": p.tolist(), "p_a": p.tolist(), "p_b": p.tolist(), "retina_like": True})
    rep = build_report(rows)
    assert rep["accuracy"] == 1.0 and rep["photo_check_rejected_fraction"] == 0.0 and rep["uncertain_fraction"] == 0.0
    assert rep["referable_by_threshold"][1]["sensitivity"] == 1.0
