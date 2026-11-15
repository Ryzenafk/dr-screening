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
from pytorch_grad_cam import GradCAM
from pytorch_grad_cam.utils.image import show_cam_on_image
from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget
from torchvision import models, transforms

MODELS_DIR = Path(__file__).parent / "models"
MODEL_A_PATH = MODELS_DIR / "model_weighted.pt"  # 224px weighted model
MODEL_B_PATH = MODELS_DIR / "model_320.pt"       # 320px preprocessed model

CLASS_NAMES = ["No DR", "Mild", "Moderate", "Severe", "Proliferative"]

# Referable DR = probability of (Moderate + Severe + Proliferative) >= threshold.
# 0.10 was chosen on pooled validation + test data from the APTOS 2019 split.
REFERABLE_THRESHOLD = float(os.getenv("REFERABLE_THRESHOLD", "0.10"))

SIZE_B = 320
MIN_SIDE = 128  # reject images smaller than this (too small to be a usable fundus photo)

NORMALIZE = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])


def _build_model(weights_path: Path) -> nn.Module:
    """Create an EfficientNet-B0 with a 5-class head and load trained weights on the CPU."""
    if not weights_path.exists():
        raise FileNotFoundError(
            f"Model file not found: {weights_path}. "
            "Copy it from Google Drive (dr_project folder) into backend/models/."
        )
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
        self.model_a = _build_model(MODEL_A_PATH)
        self.model_b = _build_model(MODEL_B_PATH)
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

    def predict(self, pil_img: Image.Image) -> dict:
        pil_img = pil_img.convert("RGB")
        if min(pil_img.size) < MIN_SIDE:
            raise ValueError(f"Image is too small. Minimum side is {MIN_SIDE} pixels.")

        rgb = np.array(pil_img)
        x_a = self._prepare_a(pil_img)
        resized_rgb, x_b = self._prepare_b(rgb)

        with torch.no_grad():
            p_a = F.softmax(self.model_a(x_a).float(), dim=1)[0]
            p_b = F.softmax(self.model_b(x_b).float(), dim=1)[0]
        probs = ((p_a + p_b) / 2).numpy()  # ensemble = average of the two models

        grade = int(probs.argmax())
        referable_prob = float(probs[2:].sum())

        # Grad-CAM heatmap from model B (needs gradients, so it is outside no_grad).
        with GradCAM(model=self.model_b, target_layers=[self.model_b.features[-1]]) as cam:
            heat = cam(input_tensor=x_b, targets=[ClassifierOutputTarget(grade)])[0]
        overlay = show_cam_on_image(resized_rgb.astype(np.float32) / 255.0, heat, use_rgb=True)

        return {
            "grade": grade,
            "grade_name": CLASS_NAMES[grade],
            "probabilities": {n: round(float(p), 4) for n, p in zip(CLASS_NAMES, probs)},
            "referable_probability": round(referable_prob, 4),
            "referable": referable_prob >= REFERABLE_THRESHOLD,
            "threshold": REFERABLE_THRESHOLD,
            "heatmap": _to_data_url(overlay),
        }
