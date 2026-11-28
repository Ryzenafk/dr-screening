"""Evaluate the two screening models on a labelled folder of retina photos (for example IDRiD) and print a report.

Run from the repository root (Colab or a laptop with the backend requirements installed):

  python tools/evaluate_external.py --images PATH/TO/IMAGES --labels PATH/TO/labels.csv --out report.json

The labels CSV needs one column with the image name and one column with the 0..4 DR grade.
Defaults match APTOS (id_code, diagnosis). For IDRiD use: --id-col "Image name" --label-col "Retinopathy grade".

The report also measures two things that need real data to calibrate:
  * how many genuine retina photos the "not a retina photo" check wrongly rejects (should be about 0%)
  * how many photos the "uncertain" rule flags, with suggested thresholds for roughly 10% flagged
Do not copy the datasets into the repository. Follow each dataset's licence and terms of use.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from eval_utils import bootstrap_ci, quadratic_kappa, referable_metrics  # noqa: E402
from quality import assess_photo, disagreement, uncertainty_reasons  # noqa: E402

THRESHOLDS = [0.05, 0.10, 0.15, 0.20]
EXTENSIONS = ["", ".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG", ".tif"]


def build_report(rows, threshold: float = 0.10) -> dict:
    """rows: list of dicts with label (int), probs, p_a, p_b (length-5 sequences) and retina_like (bool)."""
    labels = np.array([r["label"] for r in rows])
    probs = np.array([r["probs"] for r in rows])
    pred = probs.argmax(1)
    ref = probs[:, 2:].sum(1)
    tv = np.array([disagreement(r["p_a"], r["p_b"]) for r in rows])
    top = probs.max(1)
    flagged = np.array([bool(uncertainty_reasons(r["p_a"], r["p_b"], r["probs"])) for r in rows])
    recall = {}
    for c in range(5):
        m = labels == c
        if m.sum():
            recall[str(c)] = {"n": int(m.sum()), "recall": float((pred[m] == c).mean())}
    return {
        "n": len(rows),
        "class_counts": {str(c): int((labels == c).sum()) for c in range(5)},
        "referable_by_threshold": [referable_metrics(labels, ref, t) for t in THRESHOLDS],
        "accuracy": float((pred == labels).mean()),
        "quadratic_kappa": quadratic_kappa(labels, pred),
        "quadratic_kappa_ci": bootstrap_ci(quadratic_kappa, labels, pred),
        "per_class_recall": recall,
        "photo_check_rejected_fraction": float(np.mean([not r["retina_like"] for r in rows])),
        "uncertain_fraction": float(flagged.mean()),
        "suggested_MODEL_DISAGREEMENT_MAX": float(np.quantile(tv, 0.90)),
        "suggested_MIN_TOP_PROBABILITY": float(np.quantile(top, 0.10)),
        "used_threshold": threshold,
    }


def print_report(rep: dict) -> None:
    print(f"\nPhotos evaluated: {rep['n']}   class counts: {rep['class_counts']}")
    print("\n| Threshold | Sensitivity (95% CI) | Specificity (95% CI) | Missed referable | Flagged non-referable |")
    print("|---|---|---|---|---|")
    for m in rep["referable_by_threshold"]:
        print(f"| {m['threshold']:.2f} | {m['sensitivity']:.3f} ({m['sens_ci'][0]:.3f} to {m['sens_ci'][1]:.3f}) | "
              f"{m['specificity']:.3f} ({m['spec_ci'][0]:.3f} to {m['spec_ci'][1]:.3f}) | {m['fn']} of {m['tp'] + m['fn']} | {m['fp']} of {m['tn'] + m['fp']} |")
    lo, hi = rep["quadratic_kappa_ci"]
    print(f"\n5-class accuracy {rep['accuracy']:.3f}   quadratic weighted kappa {rep['quadratic_kappa']:.3f} (95% CI {lo:.3f} to {hi:.3f})")
    print("Per-class recall:", {k: round(v["recall"], 3) for k, v in rep["per_class_recall"].items()})
    print(f"\nPhoto check wrongly rejected {rep['photo_check_rejected_fraction']:.1%} of these retina photos (aim: about 0%).")
    print(f"Uncertain rule flagged {rep['uncertain_fraction']:.1%} of photos at the current thresholds.")
    print(f"For about 10% flagged try: MODEL_DISAGREEMENT_MAX={rep['suggested_MODEL_DISAGREEMENT_MAX']:.2f} MIN_TOP_PROBABILITY={rep['suggested_MIN_TOP_PROBABILITY']:.2f}")


def find_image(folder: Path, name: str):
    for ext in EXTENSIONS:
        p = folder / (name + ext)
        if p.is_file():
            return p
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--id-col", default="id_code")
    ap.add_argument("--label-col", default="diagnosis")
    ap.add_argument("--limit", type=int, default=0, help="Only use the first N photos (quick test)")
    ap.add_argument("--threshold", type=float, default=0.10)
    ap.add_argument("--out", default="report.json")
    args = ap.parse_args()

    from PIL import Image
    from inference import Screener   # needs PyTorch, loads backend/models/*.pt

    screener = Screener()
    folder, rows, missing = Path(args.images), [], 0
    with open(args.labels, newline="", encoding="utf-8-sig") as f:
        table = list(csv.DictReader(f))
    for i, rec in enumerate(table[: args.limit or None]):
        path = find_image(folder, rec[args.id_col].strip())
        if path is None:
            missing += 1
            continue
        img = Image.open(path).convert("RGB")
        out = screener.probabilities(img)
        rows.append({"label": int(rec[args.label_col]), "probs": out["probs"].tolist(), "p_a": out["p_a"].tolist(), "p_b": out["p_b"].tolist(),
                     "retina_like": assess_photo(out["rgb"])["retina_like"]})
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(table)} photos done", flush=True)
    if missing:
        print(f"Warning: {missing} listed photos were not found in {folder}")
    rep = build_report(rows, args.threshold)
    print_report(rep)
    Path(args.out).write_text(json.dumps(rep, indent=2))
    print(f"\nSaved {args.out}")


if __name__ == "__main__":
    main()
