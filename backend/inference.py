"""Inference pipeline for diabetic retinopathy (DR) screening.

Two EfficientNet-B0 models are used and their probabilities are averaged:
  * model A: plain image resized to 256, then to 224 (trained on 224px images)
  * model B: cropped, 320px, contrast-enhanced image (Ben Graham method)

The preprocessing here must match the training notebook exactly.
"""
import base64
import io
import os
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from torchvision import models, transforms

from cam import class_activation_map, overlay_heatmap
from fetch_models import ensure_file
from quality import assess_photo, disagreement, photo_check_enabled, uncertainty_reasons

MODELS_DIR = Path(__file__).parent / "models"
MODEL_A_PATH = MODELS_DIR / "model_weighted.pt"  # 224px weighted model
MODEL_B_PATH = MODELS_DIR / "model_320.pt"       # 320px preprocessed model

CLASS_NAMES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative"]

# Referable DR = probability of (Moderate + Severe + Proliferative) >= threshold.
# 0.10 was chosen on pooled validation + test data from the APTOS 2019 split.
REFERABLE_THRESHOLD = float(os.getenv("REFERABLE_THRESHOLD", "0.10"))

SIZE_B = 320
CAM_METHOD = os.getenv("CAM_METHOD", "cam").lower()   # "cam" (light, default) or "gradcam" (needs the grad-cam package)
if os.getenv("TORCH_THREADS"):
    torch.set_num_threads(int(os.getenv("TORCH_THREADS")))   # use 1 on small servers
MIN_SIDE = 128  # reject images smaller than this (too small to be a usable fundus photo)

NORMALIZE = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])


def _build_model(weights_path: Path, url_env: str = "", sha_env: str = "") -> nn.Module:
    """Create an EfficientNet-B0 with a 5-class head and load trained weights on the CPU.

    If the file is not in models/, it is downloaded from the address in the environment variable url_env.
    """
    ensure_file(weights_path, os.getenv(url_env, ""), os.getenv(sha_env, ""))
    model = models.efficientnet_b0(weights=None)
    model.classifier[1] = nn.Linear(model.classifier[1].in_features, 5)
    state = torch.load(weights_path, map_location="cpu")
    model.load_state_dict(state)
    model.eval()
    return model


def _crop_black_border(img: np.ndarray, tol: int = 7) -> np.ndarray:
    """Remove the black border around the retina circle (img is an RGB array)."""
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    mask = gray > tol
    if mask.sum() == 0:
        return img
    ys, xs = np.where(mask)
    return img[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def _to_data_url(rgb: np.ndarray) -> str:
    """Encode an RGB uint8 array as a base64 PNG data URL."""
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


class Screener:
    """Holds both models and runs the full prediction pipeline."""

    def __init__(self) -> None:
        self.model_a = _build_model(MODEL_A_PATH, "MODEL_A_URL", "MODEL_A_SHA256")
        self.model_b = _build_model(MODEL_B_PATH, "MODEL_B_URL", "MODEL_B_SHA256")
        self._tf_a = transforms.Compose(
            [transforms.Resize((224, 224)), transforms.ToTensor(), NORMALIZE]
        )
        self._tf_b = transforms.Compose([transforms.ToTensor(), NORMALIZE])

    def _prepare_a(self, pil_img: Image.Image) -> torch.Tensor:
        # Training first saved every image at 256x256, then resized to 224.
        resized = pil_img.resize((256, 256))
        return self._tf_a(resized).unsqueeze(0)

    def _prepare_b(self, rgb: np.ndarray):
        cropped = _crop_black_border(rgb)
        resized = cv2.resize(cropped, (SIZE_B, SIZE_B))
        # Ben Graham method: subtract the blurred image to highlight vessels and lesions.
        enhanced = cv2.addWeighted(
            resized, 4, cv2.GaussianBlur(resized, (0, 0), SIZE_B / 30), -4, 128
        )
        tensor = self._tf_b(Image.fromarray(enhanced)).unsqueeze(0)
        return resized, tensor

    def probabilities(self, pil_img: Image.Image) -> dict:
        """Both models' class probabilities for one photo. No photo check and no heatmap.

        Used by predict() and by the evaluation tools (tools/evaluate_external.py).
        """
        pil_img = pil_img.convert("RGB")
        rgb = np.array(pil_img)
        x_a = self._prepare_a(pil_img)
        resized_rgb, x_b = self._prepare_b(rgb)
        with torch.inference_mode():
            p_a = F.softmax(self.model_a(x_a).float(), dim=1)[0]
            # Same forward pass as model_b(x_b), but keeping the last feature maps for the heatmap.
            feats = self.model_b.features(x_b)
            logits = self.model_b.classifier(torch.flatten(self.model_b.avgpool(feats), 1))
            p_b = F.softmax(logits.float(), dim=1)[0]
        a, b = p_a.numpy(), p_b.numpy()
        return {"p_a": a, "p_b": b, "probs": (a + b) / 2, "x_b": x_b, "feats_b": feats[0].numpy(), "resized_rgb": resized_rgb, "rgb": rgb}

    def _heatmap(self, out: dict, grade: int) -> np.ndarray:
        """Heatmap of model B for the predicted grade, blended over the 320 px photo."""
        if CAM_METHOD == "gradcam":   # original method: needs the grad-cam package and a backward pass
            from pytorch_grad_cam import GradCAM
            from pytorch_grad_cam.utils.image import show_cam_on_image
            from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget

            with GradCAM(model=self.model_b, target_layers=[self.model_b.features[-1]]) as cam:
                heat = cam(input_tensor=out["x_b"], targets=[ClassifierOutputTarget(grade)])[0]
            return show_cam_on_image(out["resized_rgb"].astype(np.float32) / 255.0, heat, use_rgb=True)
        weights = self.model_b.classifier[1].weight[grade].detach().numpy()
        return overlay_heatmap(out["resized_rgb"], class_activation_map(out["feats_b"], weights))

    def predict(self, pil_img: Image.Image) -> dict:
        pil_img = pil_img.convert("RGB")
        if min(pil_img.size) < MIN_SIDE:
            raise ValueError("too_small")
        if photo_check_enabled() and not assess_photo(np.array(pil_img))["retina_like"]:
            raise ValueError("not_fundus")

        out = self.probabilities(pil_img)
        probs = out["probs"]
        grade = int(probs.argmax())
        referable_prob = float(probs[2:].sum())
        reasons = uncertainty_reasons(out["p_a"], out["p_b"], probs)

        overlay = self._heatmap(out, grade)

        return {
            "grade": grade,
            "grade_name": CLASS_NAMES[grade],
            "probabilities": {n: round(float(p), 4) for n, p in zip(CLASS_NAMES, probs)},
            "referable_probability": round(referable_prob, 4),
            "referable": referable_prob >= REFERABLE_THRESHOLD,
            "threshold": REFERABLE_THRESHOLD,
            "uncertain": bool(reasons),
            "reasons": reasons,
            "agreement": round(1.0 - disagreement(out["p_a"], out["p_b"]), 4),
            "heatmap": _to_data_url(overlay),
        }
