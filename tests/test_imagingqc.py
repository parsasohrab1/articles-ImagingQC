import numpy as np

from imagingqc.labels import categories_in_text, is_technical
from imagingqc.quality import MahalanobisQC, features, gaussian_blur


def test_negation_blocks_rotation():
    assert "rotation" not in categories_in_text("The patient is not rotated.")
    assert "rotation" in categories_in_text("The patient is rotated.")


def test_artifact_word_is_not_a_technical_label():
    assert not is_technical("The density is artifactual from overlapping vessels.")


def test_inspiration_and_limited_exam():
    assert "inspiration" in categories_in_text("Low lung volumes with bibasilar atelectasis.")
    assert "limited_exam" in categories_in_text("Technically limited exam.")
    assert "motion" in categories_in_text("The lateral view is degraded by patient motion.")


def test_features_and_conformal_flag():
    rng = np.random.default_rng(0)
    clean = rng.normal(0.45, 0.08, size=(40, 32, 32))
    clean = np.clip(clean, 0, 1)
    matrix = np.vstack([features(img) for img in clean])
    model = MahalanobisQC().fit(matrix)
    cal = model.score(matrix[:20])
    model.calibrate(cal, alpha=0.05)
    blurred = gaussian_blur(clean[-1], 2.0)
    clean_score = float(model.score(matrix[-1:].copy())[0])
    blur_score = float(model.score(features(blurred).reshape(1, -1))[0])
    assert blur_score > clean_score
    far = np.zeros(8)
    far[0] = 50
    assert bool(model.flag(model.score(far.reshape(1, -1)))[0])
