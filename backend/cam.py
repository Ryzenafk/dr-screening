"""Class activation map (CAM) helpers: a light replacement for Grad-CAM that needs no gradients.

EfficientNet ends with: last feature maps -> global average pool -> Linear. For that head, Grad-CAM on the last
feature maps gives each channel the weight  w[class, channel] / (H*W), so Grad-CAM and plain CAM produce the same
map after normalisation. CAM needs only one forward pass, so it is faster and uses much less memory
(no backward pass, no matplotlib or scikit-learn). Check it against Grad-CAM with tools/check_cam.py.
"""
import cv2
import numpy as np


def class_activation_map(features: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """features: (channels, H, W) from the last convolution block. weights: (channels,) classifier row of the class.
    Returns an (H, W) map scaled to 0..1 (negative evidence removed first)."""
    cam = np.tensordot(np.asarray(weights, dtype=np.float32), np.asarray(features, dtype=np.float32), axes=([0], [0]))
    cam = np.maximum(cam, 0)
    cam = cam - cam.min()
    return cam / (1e-7 + cam.max())


def overlay_heatmap(rgb: np.ndarray, cam: np.ndarray, image_weight: float = 0.5) -> np.ndarray:
    """Blend a jet-coloured map over an RGB uint8 image (same blending as pytorch-grad-cam's show_cam_on_image)."""
    h, w = rgb.shape[:2]
    mask = cv2.resize(cam.astype(np.float32), (w, h))
    heat = cv2.applyColorMap(np.uint8(255 * mask), cv2.COLORMAP_JET)[:, :, ::-1].astype(np.float32) / 255.0
    img = rgb.astype(np.float32) / 255.0
    out = (1 - image_weight) * heat + image_weight * img
    out = out / max(float(out.max()), 1e-7)
    return np.uint8(255 * out)
