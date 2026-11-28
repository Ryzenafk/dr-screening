import numpy as np

from quality import assess_photo, disagreement, uncertainty_reasons

RNG = np.random.default_rng(0)


def textured(h, w, rgb, noise=22):
    base = np.ones((h, w, 3), dtype=np.float32) * np.array(rgb, dtype=np.float32)
    base += RNG.normal(0, noise, size=base.shape)
    return np.clip(base, 0, 255).astype(np.uint8)


def fundus_disc(size=600, rgb=(200, 110, 45)):
    img = np.zeros((size, size, 3), dtype=np.uint8)
    yy, xx = np.mgrid[:size, :size]
    inside = (yy - size / 2) ** 2 + (xx - size / 2) ** 2 <= (size * 0.47) ** 2
    img[inside] = textured(size, size, rgb)[inside]
    return img


def test_fundus_like_disc_is_accepted():
    assert assess_photo(fundus_disc())["retina_like"]


def test_dark_fundus_is_accepted():
    assert assess_photo(fundus_disc(rgb=(90, 45, 18)))["retina_like"]


def test_frame_filling_orange_photo_is_accepted():
    assert assess_photo(textured(500, 700, (190, 100, 50)))["retina_like"]


def test_non_retina_photos_are_rejected():
    cases = {
        "skin_like": textured(500, 500, (200, 150, 130)),
        "document": textured(600, 450, (240, 240, 240), noise=4),
        "blue_sky": textured(500, 700, (90, 140, 220)),
        "leaf": textured(500, 500, (60, 150, 60)),
        "noise": RNG.integers(0, 255, size=(400, 400, 3), dtype=np.uint8),
        "black": np.zeros((300, 300, 3), dtype=np.uint8),
    }
    for name, img in cases.items():
        assert not assess_photo(img)["retina_like"], name


def test_agreement_and_confidence_flags():
    same = [0.1, 0.1, 0.6, 0.1, 0.1]
    assert uncertainty_reasons(same, same, same) == []
    assert "models_disagree" in uncertainty_reasons([1, 0, 0, 0, 0], [0, 0, 0, 0, 1], [0.5, 0, 0, 0, 0.5])
    assert "low_confidence" in uncertainty_reasons([0.2] * 5, [0.2] * 5, [0.2] * 5)
    assert disagreement([1, 0], [1, 0]) == 0.0
    assert abs(disagreement([1, 0], [0, 1]) - 1.0) < 1e-9
