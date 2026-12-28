"""WardLight AI machine learning evaluation visualizations."""

import joblib
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

from app.ml.train import DATA


def main():

    # Load calibrated machine learning model.
    bundle = joblib.load(
        DATA / "isolation_v1_1.joblib"
    )

    model = bundle["model"]

    limits = [
        -model.offset_,
        bundle["threshold"],
    ]

    # Load synthetic testing observations.
    df = pd.read_csv(
        DATA / "wardlight_synthetic_v1.csv"
    )

    test = df.loc[
        df["split"] == "test"
    ]

    y = test["injected_shift"].to_numpy()

    scores = -model.score_samples(
        test[bundle["features"]]
    )

    # Create output directory.
    out = DATA / "charts"

    out.mkdir(
        parents=True,
        exist_ok=True,
    )

    # WardLight AI colour palette.
    plt.style.use("dark_background")

    cyan = "#42e8d0"
    gold = "#ffbc65"
    blue = "#5686db"
    pink = "#dc779d"

    # Global visualization styling.
    plt.rcParams.update({
        "figure.facecolor": "#081325",
        "axes.facecolor": "#102039",
        "axes.edgecolor": "#39506a",
        "axes.titlepad": 14,
        "axes.labelpad": 10,
        "axes.grid": True,
        "grid.alpha": 0.12,
        "axes.axisbelow": True,
        "lines.linewidth": 2.4,
        "legend.frameon": False,
        "font.size": 11,
        "axes.titlesize": 15,
        "axes.labelsize": 11,
    })

    # --------------------------------------------------
    # Chart layout configuration
    # --------------------------------------------------

    def chart(title, xlabel, ylabel):

        fig, ax = plt.subplots(
            figsize=(10, 6),
        )

        fig.subplots_adjust(
            left=0.15,
            right=0.93,
            bottom=0.18,
            top=0.80,
        )

        fig.text(
            0.15,
            0.92,
            "WARDLIGHT AI   /   SYNTHETIC BENCHMARK",
            color=cyan,
            weight="bold",
            fontsize=12,
        )

        ax.set(
            title=title,
            xlabel=xlabel,
            ylabel=ylabel,
        )

        return ax

    # --------------------------------------------------
    # Save charts with corrected margins
    # --------------------------------------------------

    def save(ax, name):

        path = out / f"{name}.png"

        ax.figure.savefig(
            path,
            dpi=180,
            bbox_inches="tight",
            pad_inches=0.2,
            facecolor="#081325",
        )

        plt.close(ax.figure)

        print("Generated:", path)

    # --------------------------------------------------
    # Threshold marker configuration
    # --------------------------------------------------

    def markers(ax):

        for t, color, label in zip(
            limits,
            [gold, cyan],
            ["Default", "Calibrated"],
        ):

            ax.axvline(
                t,
                color=color,
                ls="--",
                linewidth=2.2,
                label=f"{label} {t:.4f}",
            )

        ax.legend()

    print("=" * 60)
    print("WARDLIGHT AI")
    print("Machine Learning Evaluation Charts")
    print("=" * 60)

    print("Model version:", bundle.get("version", "Test fixture"))
    print("Testing observations:", len(test))
    print("Default threshold:", limits[0])
    print("Calibrated threshold:", limits[1])

    # --------------------------------------------------
    # Chart 1: Confusion matrix
    # --------------------------------------------------

    matrices = [
        confusion_matrix(
            y,
            scores > t,
            labels=[0, 1],
        )
        for t in limits
    ]

    ax = chart(
        "Calibrated decisions",
        "Model decision",
        "Synthetic label",
    )

    sns.heatmap(
        matrices[1],
        annot=True,
        fmt="d",
        cmap="Blues",
        linewidths=0.5,
        annot_kws={
            "size": 13,
            "weight": "bold",
        },
        xticklabels=[
            "Unflagged",
            "Flagged",
        ],
        yticklabels=[
            "Unshifted",
            "Shifted",
        ],
        ax=ax,
    )

    ax.tick_params(
        axis="y",
        labelrotation=0,
    )

    save(ax, "01_confusion")

    # --------------------------------------------------
    # Chart 2: ROC curve
    # --------------------------------------------------

    fpr, tpr, _ = roc_curve(
        y,
        scores,
    )

    auc = roc_auc_score(
        y,
        scores,
    )

    ax = chart(
        f"ROC curve   ·   AUC {auc:.4f}",
        "False positive rate",
        "True positive rate",
    )

    ax.plot(
        [0, 1],
        [0, 1],
        "--",
        color=gold,
        label="Random baseline",
    )

    ax.plot(
        fpr,
        tpr,
        color=cyan,
        label="Isolation Forest",
    )

    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.05)

    ax.legend(
        loc="lower right",
    )

    save(ax, "02_roc")

    # --------------------------------------------------
    # Chart 3: Precision-recall curve
    # --------------------------------------------------

    p, r, thresholds = precision_recall_curve(
        y,
        scores,
    )

    ap = average_precision_score(
        y,
        scores,
    )

    ax = chart(
        f"Precision and recall   ·   Average precision {ap:.4f}",
        "Recall",
        "Precision",
    )

    ax.axhline(
        y.mean(),
        color=gold,
        ls="--",
        label="Shift prevalence",
    )

    ax.step(
        r,
        p,
        where="post",
        color=cyan,
        label="Isolation Forest",
    )

    ax.set_xlim(-0.02, 1.02)
    ax.set_ylim(-0.02, 1.05)

    ax.legend(
        loc="center left",
    )

    save(ax, "03_precision_recall")

    # --------------------------------------------------
    # Chart 4: Anomaly score distribution
    # --------------------------------------------------

    ax = chart(
        "Anomaly score distribution",
        "Anomaly score",
        "Observations",
    )

    ax.hist(
        [
            scores[y == 0],
            scores[y == 1],
        ],
        bins=40,
        stacked=True,
        color=[
            blue,
            pink,
        ],
        label=[
            "Unshifted",
            "Shifted",
        ],
    )

    markers(ax)

    save(ax, "04_scores")

    # --------------------------------------------------
    # Chart 5: Calibration comparison
    # --------------------------------------------------

    ax = chart(
        "Threshold comparison",
        "Outcome",
        "Observations",
    )

    x = np.arange(3)

    for i, matrix in enumerate(matrices):

        tn, fp, fn, tp = matrix.ravel()

        bars = ax.bar(
            x + (i - 0.5) * 0.36,
            [tp, fp, fn],
            0.36,
            color=[gold, cyan][i],
            label=[
                "Default",
                "Calibrated",
            ][i],
        )

        ax.bar_label(
            bars,
            padding=4,
            fontsize=11,
            color="white",
        )

    ax.set_xticks(
        x,
        [
            "Detected shifts",
            "False positives",
            "Missed shifts",
        ],
    )

    ax.margins(y=0.20)

    ax.legend(
        loc="upper right",
    )

    save(ax, "05_comparison")

    # --------------------------------------------------
    # Chart 6: Threshold sensitivity
    # --------------------------------------------------

    ax = chart(
        "Threshold sensitivity",
        "Score threshold",
        "Metric value",
    )

    ax.plot(
        thresholds,
        p[1:],
        color="#88aaff",
        label="Precision",
    )

    ax.plot(
        thresholds,
        r[1:],
        color="#f78ab3",
        label="Recall",
    )

    ax.set_ylim(-0.03, 1.06)

    markers(ax)

    save(ax, "06_sensitivity")

    # --------------------------------------------------
    # Completion summary
    # --------------------------------------------------

    print("\n" + "=" * 60)
    print("All six charts generated successfully!")
    print("Output directory:", out)
    print("Export resolution: 180 DPI")
    print("Output format: PNG")
    print("Corrected chart margins: Enabled")
    print("=" * 60)


if __name__ == "__main__":
    main()