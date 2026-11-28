"""Check that the light CAM heatmap matches Grad-CAM on real photos (run once on your laptop).

  python tools/check_cam.py --images PATH/TO/PHOTOS --limit 5

Needs the grad-cam package (it is in backend/requirements.txt). Prints the mean absolute difference between the two
maps (0 = identical). Values below about 0.02 mean the light method is safe to use.
"""
import argparse
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from cam import class_activation_map  # noqa: E402
from inference import Screener  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--limit", type=int, default=5)
    args = ap.parse_args()
    from pytorch_grad_cam import GradCAM
    from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget

    screener, diffs = Screener(), []
    files = [p for p in sorted(Path(args.images).iterdir()) if p.suffix.lower() in (".png", ".jpg", ".jpeg")][: args.limit]
    for path in files:
        out = screener.probabilities(Image.open(path).convert("RGB"))
        grade = int(out["probs"].argmax())
        ours = cv2.resize(class_activation_map(out["feats_b"], screener.model_b.classifier[1].weight[grade].detach().numpy()), (320, 320))
        with GradCAM(model=screener.model_b, target_layers=[screener.model_b.features[-1]]) as cam:
            theirs = cam(input_tensor=out["x_b"], targets=[ClassifierOutputTarget(grade)])[0]
        diffs.append(float(np.abs(ours - theirs).mean()))
        print(f"{path.name}: grade {grade}, mean difference {diffs[-1]:.4f}")
    print(f"\nAverage difference over {len(diffs)} photos: {np.mean(diffs):.4f}")


if __name__ == "__main__":
    main()
