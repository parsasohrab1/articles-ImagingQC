"""Study-level quality screen on the Open-i Indiana chest radiographs.

The Mahalanobis model is fit only on images from studies whose findings and
impression do not mention a technical limitation. The flag is a split-conformal
quantile of the study-level mean score. Report labels are used for evaluation
and for one supervised baseline, not for fitting the screen.

Usage:
  PYTHONPATH=src python research/run_study.py \
      --reports data/ecgen-radiology --images data/png
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from imagingqc.quality import FEATURE_NAMES, MahalanobisQC, features, gaussian_blur
from imagingqc.reports import load_studies

ALPHA = 0.05
SPLIT = (0.6, 0.2, 0.2)
SEED = 0
N_BOOT = 2000
RESIZE = 256
BLUR_SIGMAS = (0.8, 1.5, 2.5)


def _load_grey(path: Path) -> np.ndarray:
    image = Image.open(path).convert("L").resize((RESIZE, RESIZE), Image.Resampling.BILINEAR)
    return np.asarray(image, dtype=np.float64) / 255.0


def _stratified_split(study_ids: list[str], positive: dict[str, bool], rng: np.random.Generator):
    groups = {True: [], False: []}
    for study_id in study_ids:
        groups[bool(positive[study_id])].append(study_id)
    train, cal, test = [], [], []
    for label in (False, True):
        ids = np.array(groups[label])
        rng.shuffle(ids)
        n = len(ids)
        n_test = int(round(SPLIT[2] * n))
        n_cal = int(round(SPLIT[1] * n))
        test.extend(ids[:n_test].tolist())
        cal.extend(ids[n_test : n_test + n_cal].tolist())
        train.extend(ids[n_test + n_cal :].tolist())
    return train, cal, test


def _auroc(y: np.ndarray, score: np.ndarray) -> float:
    return float(roc_auc_score(y, score))


def _bootstrap_ci(y: np.ndarray, score: np.ndarray, other: np.ndarray | None, rng: np.random.Generator):
    n = len(y)
    own, diff = [], []
    for _ in range(N_BOOT):
        take = rng.integers(0, n, n)
        if len(np.unique(y[take])) < 2:
            continue
        a = _auroc(y[take], score[take])
        own.append(a)
        if other is not None:
            diff.append(a - _auroc(y[take], other[take]))
    own_arr = np.array(own)
    out = {
        "auroc": _auroc(y, score),
        "ci95": [float(np.percentile(own_arr, 2.5)), float(np.percentile(own_arr, 97.5))],
        "n_bootstrap_used": int(len(own_arr)),
    }
    if other is not None:
        diff_arr = np.array(diff)
        out["difference_vs_reference"] = float(_auroc(y, score) - _auroc(y, other))
        out["difference_ci95"] = [
            float(np.percentile(diff_arr, 2.5)),
            float(np.percentile(diff_arr, 97.5)),
        ]
    return out


def _curve(y: np.ndarray, score: np.ndarray) -> dict:
    fpr, tpr, _ = roc_curve(y, score)
    step = max(1, len(fpr) // 200)
    return {"fpr": fpr[::step].round(4).tolist(), "tpr": tpr[::step].round(4).tolist()}


def _r(value: float, digits: int = 3) -> str:
    return f"{value:.{digits}f}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reports", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path(__file__).with_name("results.json"))
    parser.add_argument("--figures", type=Path, default=Path(__file__).with_name("figures"))
    args = parser.parse_args()

    studies = [row for row in load_studies(args.reports) if row["image_ids"]]
    by_id = {row["study_id"]: row for row in studies}
    print(f"studies with images: {len(studies)}")

    image_study = []
    image_ids = []
    matrix_rows = []
    missing = 0
    for study in studies:
        for image_id in study["image_ids"]:
            path = args.images / f"{image_id}.png"
            if not path.is_file():
                missing += 1
                continue
            matrix_rows.append(features(_load_grey(path)))
            image_study.append(study["study_id"])
            image_ids.append(image_id)
            if len(matrix_rows) % 1000 == 0:
                print(f"features {len(matrix_rows)}")
    if missing:
        raise SystemExit(f"missing images: {missing}")
    matrix = np.vstack(matrix_rows)
    image_study = np.array(image_study)
    print("feature matrix", matrix.shape)

    positive = {row["study_id"]: row["positive"] for row in studies}
    rng = np.random.default_rng(SEED)
    train_ids, cal_ids, test_ids = _stratified_split(list(by_id), positive, rng)
    split_of = {}
    for name, ids in ("train", train_ids), ("cal", cal_ids), ("test", test_ids):
        for study_id in ids:
            split_of[study_id] = name

    def study_mean(score_image: np.ndarray, ids: list[str]) -> np.ndarray:
        out = []
        for study_id in ids:
            mask = image_study == study_id
            out.append(float(score_image[mask].mean()))
        return np.array(out)

    neg_train = image_study
    # image rows whose study is a negative training study
    fit_mask = np.array(
        [split_of[s] == "train" and not positive[s] for s in image_study]
    )
    model = MahalanobisQC().fit(matrix[fit_mask])
    image_score = model.score(matrix)
    sharp = -matrix[:, FEATURE_NAMES.index("log_laplacian_variance")]
    aerated = -matrix[:, FEATURE_NAMES.index("aerated_fraction")]

    def pack(ids: list[str]) -> dict[str, np.ndarray]:
        y = np.array([1 if positive[s] else 0 for s in ids])
        return {
            "y": y,
            "mahalanobis": study_mean(image_score, ids),
            "laplacian": study_mean(sharp, ids),
            "aerated": study_mean(aerated, ids),
            "mean_features": np.vstack(
                [matrix[image_study == s].mean(axis=0) for s in ids]
            ),
        }

    train_pack = pack(train_ids)
    cal_pack = pack(cal_ids)
    test_pack = pack(test_ids)
    def operating_point(cal_scores: np.ndarray, cal_y: np.ndarray, test_scores: np.ndarray, test_y: np.ndarray):
        ordered = np.sort(cal_scores[cal_y == 0])
        n = len(ordered)
        k = int(np.ceil((n + 1) * (1 - ALPHA)))
        threshold = float(ordered[min(k, n) - 1])
        flagged = test_scores > threshold
        sensitivity = float(flagged[test_y == 1].mean())
        false_flag = float(flagged[test_y == 0].mean())
        return threshold, sensitivity, false_flag

    y_test = test_pack["y"]
    mah_threshold, sensitivity, false_flag = operating_point(
        cal_pack["mahalanobis"], cal_pack["y"], test_pack["mahalanobis"], y_test
    )
    model.threshold = mah_threshold
    model.alpha = ALPHA
    lap_threshold, lap_sens, lap_fpr = operating_point(
        cal_pack["laplacian"], cal_pack["y"], test_pack["laplacian"], y_test
    )
    aer_threshold, aer_sens, aer_fpr = operating_point(
        cal_pack["aerated"], cal_pack["y"], test_pack["aerated"], y_test
    )

    clf = make_pipeline(
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    clf.fit(train_pack["mean_features"], train_pack["y"])
    supervised = clf.predict_proba(test_pack["mean_features"])[:, 1]

    boot_rng = np.random.default_rng(SEED)
    mah = _bootstrap_ci(y_test, test_pack["mahalanobis"], test_pack["laplacian"], boot_rng)
    lap = _bootstrap_ci(y_test, test_pack["laplacian"], None, boot_rng)
    aer = _bootstrap_ci(y_test, test_pack["aerated"], test_pack["laplacian"], boot_rng)
    sup = _bootstrap_ci(y_test, supervised, test_pack["laplacian"], boot_rng)

    # Synthetic blur probe on test studies that the report did not flag.
    # Reloads those images. This arm is labelled synthetic in the results.
    blur_rates = {}
    neg_test_ids = [s for s in test_ids if not positive[s]]
    probe_ids = neg_test_ids[: min(200, len(neg_test_ids))]
    for sigma in BLUR_SIGMAS:
        scores = []
        for study_id in probe_ids:
            rows = []
            for image_id in by_id[study_id]["image_ids"]:
                grey = gaussian_blur(_load_grey(args.images / f"{image_id}.png"), sigma)
                grey = np.clip(grey, 0.0, 1.0)
                rows.append(features(grey))
            scores.append(float(model.score(np.vstack(rows)).mean()))
        blur_rates[str(sigma)] = {
            "n_studies": len(probe_ids),
            "flag_rate": float(model.flag(np.array(scores)).mean()),
            "mean_score": float(np.mean(scores)),
        }
        print("blur", sigma, blur_rates[str(sigma)])

    category_counts = {name: 0 for name in ("exposure", "motion", "rotation", "inspiration", "limited_exam")}
    for study in studies:
        for name in study["categories"]:
            category_counts[name] += 1

    def counts(ids: list[str]) -> dict:
        ys = [positive[s] for s in ids]
        return {"n": len(ids), "n_positive": int(sum(ys))}

    curves = {
        "mahalanobis": _curve(y_test, test_pack["mahalanobis"]),
        "laplacian": _curve(y_test, test_pack["laplacian"]),
        "aerated": _curve(y_test, test_pack["aerated"]),
        "supervised_logistic": _curve(y_test, supervised),
    }
    hist = {
        "negative": test_pack["mahalanobis"][y_test == 0].round(4).tolist(),
        "positive": test_pack["mahalanobis"][y_test == 1].round(4).tolist(),
    }

    reported = {
        "n_studies": str(len(studies)),
        "n_images": str(len(image_ids)),
        "n_positive": str(int(sum(positive.values()))),
        "prevalence": _r(sum(positive.values()) / len(studies)),
        "n_train": str(counts(train_ids)["n"]),
        "n_train_positive": str(counts(train_ids)["n_positive"]),
        "n_cal": str(counts(cal_ids)["n"]),
        "n_cal_positive": str(counts(cal_ids)["n_positive"]),
        "n_test": str(counts(test_ids)["n"]),
        "n_test_positive": str(counts(test_ids)["n_positive"]),
        "n_fit_images": str(int(fit_mask.sum())),
        "mahalanobis_auroc": _r(mah["auroc"]),
        "mahalanobis_ci_low": _r(mah["ci95"][0]),
        "mahalanobis_ci_high": _r(mah["ci95"][1]),
        "laplacian_auroc": _r(lap["auroc"]),
        "laplacian_ci_low": _r(lap["ci95"][0]),
        "laplacian_ci_high": _r(lap["ci95"][1]),
        "aerated_auroc": _r(aer["auroc"]),
        "aerated_ci_low": _r(aer["ci95"][0]),
        "aerated_ci_high": _r(aer["ci95"][1]),
        "supervised_auroc": _r(sup["auroc"]),
        "supervised_ci_low": _r(sup["ci95"][0]),
        "supervised_ci_high": _r(sup["ci95"][1]),
        "difference": _r(mah["difference_vs_reference"]),
        "difference_ci_low": _r(mah["difference_ci95"][0]),
        "difference_ci_high": _r(mah["difference_ci95"][1]),
        "sensitivity": _r(sensitivity),
        "false_flag_rate": _r(false_flag),
        "laplacian_sensitivity": _r(lap_sens),
        "laplacian_false_flag_rate": _r(lap_fpr),
        "aerated_sensitivity": _r(aer_sens),
        "aerated_false_flag_rate": _r(aer_fpr),
        "aerated_difference": _r(aer["difference_vs_reference"]),
        "aerated_difference_ci_low": _r(aer["difference_ci95"][0]),
        "aerated_difference_ci_high": _r(aer["difference_ci95"][1]),
        "supervised_difference": _r(sup["difference_vs_reference"]),
        "supervised_difference_ci_low": _r(sup["difference_ci95"][0]),
        "supervised_difference_ci_high": _r(sup["difference_ci95"][1]),
        "threshold": _r(model.threshold, 2),
        "alpha": _r(ALPHA, 2),
        "inspiration_n": str(category_counts["inspiration"]),
        "rotation_n": str(category_counts["rotation"]),
        "limited_exam_n": str(category_counts["limited_exam"]),
        "motion_n": str(category_counts["motion"]),
        "exposure_n": str(category_counts["exposure"]),
        "blur_0.8": _r(blur_rates["0.8"]["flag_rate"]),
        "blur_1.5": _r(blur_rates["1.5"]["flag_rate"]),
        "blur_2.5": _r(blur_rates["2.5"]["flag_rate"]),
        "blur_n": str(blur_rates["1.5"]["n_studies"]),
    }
    low, high = mah["difference_ci95"]
    if low > 0:
        decision = (
            "The interval lies above zero, so the multivariate screen ranked "
            "report-documented limitations above the Laplacian screen."
        )
    elif high < 0:
        decision = (
            "The interval lies below zero, so the Laplacian screen ranked "
            "report-documented limitations above the multivariate screen."
        )
    else:
        decision = (
            "The interval includes zero, so these data do not show that the "
            "multivariate screen ranks report-documented limitations above the Laplacian screen."
        )
    reported["decision"] = decision

    results = {
        "dataset": "Open-i Indiana University chest radiographs",
        "resize": RESIZE,
        "alpha": ALPHA,
        "seed": SEED,
        "n_bootstrap": N_BOOT,
        "feature_names": list(FEATURE_NAMES),
        "study_score": "mean of image scores in the study",
        "fit": "Mahalanobis covariance on images from negative training studies only",
        "n_studies": len(studies),
        "n_images": len(image_ids),
        "n_positive_studies": int(sum(positive.values())),
        "category_counts": category_counts,
        "split": {
            "train": counts(train_ids),
            "calibration": counts(cal_ids),
            "test": counts(test_ids),
            "n_fit_images": int(fit_mask.sum()),
        },
        "threshold": model.threshold,
        "test_operating_point": {
            "sensitivity": sensitivity,
            "false_flag_rate": false_flag,
            "n_flagged": int((test_pack["mahalanobis"] > model.threshold).sum()),
            "laplacian_sensitivity": lap_sens,
            "laplacian_false_flag_rate": lap_fpr,
            "aerated_sensitivity": aer_sens,
            "aerated_false_flag_rate": aer_fpr,
        },
        "mahalanobis": mah,
        "laplacian": lap,
        "aerated": aer,
        "supervised_logistic": sup,
        "synthetic_blur_probe": {
            "labelled": "synthetic",
            "description": "Gaussian blur applied to test studies whose reports did not mention a technical limitation",
            "rates": blur_rates,
        },
        "curves": curves,
        "score_histogram": hist,
        "reported": reported,
    }

    args.figures.mkdir(parents=True, exist_ok=True)
    _plot(results, args.figures)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(results, indent=1))
    print(json.dumps(reported, indent=1))


def _plot(results: dict, fig_dir: Path) -> None:
    curves = results["curves"]
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    style = {
        "mahalanobis": ("Mahalanobis", "#1f4e79"),
        "laplacian": ("Laplacian variance", "#b85c38"),
        "aerated": ("Aerated fraction", "#2f6f4e"),
        "supervised_logistic": ("Supervised logistic (uses labels)", "#6b6b6b"),
    }
    for key, (label, color) in style.items():
        ax.plot(curves[key]["fpr"], curves[key]["tpr"], color=color, lw=2, label=label)
    ax.plot([0, 1], [0, 1], color="#bbbbbb", lw=1)
    ax.set_xlabel("False flag rate")
    ax.set_ylabel("Sensitivity for a report-documented limitation")
    ax.set_title("Held-out Open-i studies")
    ax.legend(frameon=False, fontsize=8)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig1_roc.png", dpi=200)
    plt.close(fig)

    hist = results["score_histogram"]
    fig, ax = plt.subplots(figsize=(6.2, 4.4))
    bins = 30
    ax.hist(hist["negative"], bins=bins, density=True, alpha=0.65, color="#9bb8d3", label="No technical phrase")
    ax.hist(hist["positive"], bins=bins, density=True, alpha=0.65, color="#b85c38", label="Technical phrase")
    ax.axvline(results["threshold"], color="#1f4e79", lw=1.5, label="Conformal threshold")
    ax.set_xlabel("Mean Mahalanobis score of the study")
    ax.set_ylabel("Density")
    ax.set_title("Held-out studies")
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_dir / "fig2_scores.png", dpi=200)
    plt.close(fig)

    rates = results["synthetic_blur_probe"]["rates"]
    sigmas = sorted(rates, key=float)
    flags = [rates[key]["flag_rate"] for key in sigmas]
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    ax.bar([str(s) for s in sigmas], flags, color="#1f4e79")
    ax.set_ylim(0, 1)
    ax.set_xlabel("Injected Gaussian blur (pixels at 256 x 256)")
    ax.set_ylabel("Flag rate")
    ax.set_title("Synthetic probe on reports with no technical phrase")
    fig.tight_layout()
    fig.savefig(fig_dir / "fig3_synthetic_blur.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
