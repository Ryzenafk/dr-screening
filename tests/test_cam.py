import numpy as np

from cam import class_activation_map, overlay_heatmap


def test_cam_is_scaled_and_follows_the_weights():
    feats = np.zeros((3, 4, 4), dtype=np.float32)
    feats[0, 1, 1] = 5.0          # channel 0 fires at one spot
    feats[1, 3, 3] = 5.0          # channel 1 fires at another
    cam = class_activation_map(feats, np.array([1.0, -1.0, 0.0]))
    assert cam.shape == (4, 4) and cam.min() >= 0 and abs(cam.max() - 1.0) < 1e-3
    assert cam[1, 1] == cam.max() and cam[3, 3] == 0      # negative evidence is removed


def test_overlay_has_the_photo_size_and_valid_pixels():
    rgb = np.full((40, 60, 3), 120, dtype=np.uint8)
    out = overlay_heatmap(rgb, np.random.default_rng(0).random((10, 10)))
    assert out.shape == (40, 60, 3) and out.dtype == np.uint8


def test_flat_map_does_not_crash():
    assert class_activation_map(np.zeros((2, 3, 3)), np.array([1.0, 1.0])).max() == 0
