import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
from matplotlib.patches import Patch
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.8,
    "ytick.labelsize": 8.8,
    "legend.fontsize": 8.5,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
})

MODEL_ORDER = ["Logistic Regression", "Random Forest", "RBF-SVM", "MLP"]
SHORT_LABELS = {
    "Logistic Regression": "Logistic Reg.",
    "Random Forest": "Random Forest",
    "RBF-SVM": "RBF-SVM",
    "MLP": "MLP",
}


def save_both(fig, stem: Path):
    fig.savefig(stem.with_suffix(".png"), dpi=300, pad_inches=0.08)
    fig.savefig(stem.with_suffix(".pdf"), pad_inches=0.08)
    plt.close(fig)
    print(f"Saved {stem.with_suffix('.png')} and {stem.with_suffix('.pdf')}", flush=True)


def plot_paired_slope(df_folds: pd.DataFrame, out_dir: Path):
    fig, axes = plt.subplots(1, 4, figsize=(9.6, 3.3), sharey=True)
    fig.subplots_adjust(wspace=0.14)

    for ax, m_name in zip(axes, MODEL_ORDER):
        d0 = df_folds[(df_folds["model"] == m_name) & (df_folds["split"] == "L0")].sort_values(["repeat", "fold"])
        d2 = df_folds[(df_folds["model"] == m_name) & (df_folds["split"] == "L2")].sort_values(["repeat", "fold"])
        y0 = d0["bal_acc"].to_numpy() * 100.0
        y2 = d2["bal_acc"].to_numpy() * 100.0

        for v0, v2 in zip(y0, y2):
            ax.plot([0, 1], [v0, v2], color="#777777", alpha=0.42, linewidth=0.9, zorder=1)
        ax.scatter(np.zeros_like(y0), y0, color="#D55E00", marker="o", s=18, alpha=0.65, edgecolors="none", zorder=2)
        ax.scatter(np.ones_like(y2), y2, color="#0072B2", marker="s", s=18, alpha=0.65, edgecolors="none", zorder=2)

        m0, m2 = float(np.mean(y0)), float(np.mean(y2))
        ax.plot([0, 1], [m0, m2], color="#111111", linewidth=2.2, zorder=4)
        ax.scatter([0], [m0], color="#D55E00", marker="o", s=65, edgecolors="#111111", linewidths=1.1, zorder=5, label="L0 (Segment-wise)")
        ax.scatter([1], [m2], color="#0072B2", marker="s", s=60, edgecolors="#111111", linewidths=1.1, zorder=5, label="L2 (Subject-wise)")

        ax.axhline(50.0, color="#555555", linestyle="--", linewidth=0.9, zorder=0)
        ax.grid(axis="y", linestyle=":", linewidth=0.6, color="#CCCCCC")
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["L0", "L2"], fontweight="bold")
        ax.set_xlim(-0.38, 1.38)
        ax.set_ylim(45, 106)
        ax.set_title(SHORT_LABELS[m_name], fontweight="bold", pad=8)

        ax.text(0.5, 101.2, f"Δ = {m2 - m0:.1f} pp", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
        ax.text(-0.04, m0 - 4.8, f"{m0:.1f}%", ha="right", va="top", fontsize=7.8, fontweight="bold", color="#8A3B00")
        ax.text(1.04, m2 - 4.8, f"{m2:.1f}%", ha="left", va="top", fontsize=7.8, fontweight="bold", color="#004C77")

    axes[0].set_ylabel("Balanced Accuracy (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False)
    save_both(fig, out_dir / "fig_a_paired_slope_l0_l2")


def plot_stability_all_models(sanity: dict, out_dir: Path):
    stab = sanity["task_5c_stability_all_models"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.8, 3.5), sharey=False)
    fig.subplots_adjust(wspace=0.28)

    x = np.arange(len(MODEL_ORDER))
    w = 0.35

    for ax, metric_key, perm_key, ylabel, title in [
        (ax1, "real_top10_jaccard", "perm_top10_jaccard", "Pairwise Top-10 Jaccard Overlap", "(a) Top-10 Feature Set Stability"),
        (ax2, "real_spearman_rho", "perm_spearman_rho", "Pairwise Spearman Rank Correlation (ρ)", "(b) Full-Vector Attribution Rank Stability"),
    ]:
        real_means = [stab[m][metric_key]["mean"] for m in MODEL_ORDER]
        real_sds = [stab[m][metric_key]["sd"] for m in MODEL_ORDER]
        perm_means = [stab[m][perm_key]["mean"] for m in MODEL_ORDER]
        perm_sds = [stab[m][perm_key]["sd"] for m in MODEL_ORDER]

        ax.bar(
            x - w / 2,
            real_means,
            w,
            yerr=real_sds,
            capsize=3,
            color="#0072B2",
            edgecolor="#111111",
            linewidth=0.8,
            error_kw={"elinewidth": 1.0, "ecolor": "#111111"},
            label="Real labels (mean ± SD)",
            zorder=3,
        )
        ax.bar(
            x + w / 2,
            perm_means,
            w,
            yerr=perm_sds,
            capsize=3,
            color="#E69F00",
            edgecolor="#111111",
            hatch="///",
            linewidth=0.8,
            error_kw={"elinewidth": 1.0, "ecolor": "#111111"},
            label="Label-permuted baseline (mean ± SD)",
            zorder=3,
        )
        ax.axhline(0.0, color="#666666", linestyle="--", linewidth=0.8)
        ax.grid(axis="y", linestyle=":", linewidth=0.6, color="#CCCCCC", zorder=0)
        ax.set_xticks(x)
        ax.set_xticklabels([SHORT_LABELS[m] for m in MODEL_ORDER], rotation=12, ha="right")
        ax.set_ylabel(ylabel)
        ax.set_title(title, fontweight="bold", pad=8)

        for xi, rm, rs, pm, ps in zip(x, real_means, real_sds, perm_means, perm_sds):
            ax.text(xi - w / 2, rm + rs + 0.015, f"{rm:.2f}", ha="center", va="bottom", fontsize=7.6, fontweight="bold")
            ax.text(xi + w / 2, pm + ps + 0.015, f"{pm:.2f}", ha="center", va="bottom", fontsize=7.6)

    ax1.set_ylim(0.0, 0.50)
    ax2.set_ylim(-0.15, 0.62)
    handles, labels = ax1.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=2, frameon=False)
    save_both(fig, out_dir / "fig_b_stability_all_models")


def plot_feature_frequencies(sanity: dict, out_dir: Path):
    stab = sanity["task_5c_stability_all_models"]
    # Collect per-feature selection_pct across all 4 models and rank by mean selection_pct
    feat_map = {}
    for m in MODEL_ORDER:
        for item in stab[m]["feature_frequencies"]:
            feat_map.setdefault(item["feature"], {})[m] = item["selection_pct"]

    ranked_feats = sorted(
        feat_map.keys(),
        key=lambda f: np.mean([feat_map[f][m] for m in MODEL_ORDER]),
        reverse=True,
    )[:15]

    mat = np.array([[feat_map[f][m] for m in MODEL_ORDER] for f in ranked_feats], dtype=float)
    fig, ax = plt.subplots(figsize=(6.4, 5.0))
    im = ax.imshow(mat, cmap="YlGnBu", aspect="auto", vmin=0, vmax=100)

    ax.set_xticks(np.arange(len(MODEL_ORDER)))
    ax.set_xticklabels([SHORT_LABELS[m] for m in MODEL_ORDER], fontweight="bold")
    ax.set_yticks(np.arange(len(ranked_feats)))
    ax.set_yticklabels([f.replace("_", " ") for f in ranked_feats])
    ax.spines["top"].set_visible(True)
    ax.spines["right"].set_visible(True)

    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            val = mat[i, j]
            txt_col = "white" if val >= 52 else "#111111"
            ax.text(j, i, f"{val:.0f}%", ha="center", va="center", color=txt_col, fontsize=8.2, fontweight="bold" if val >= 40 else "normal")

    cbar = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.04)
    cbar.set_label("Top-10 Selection Frequency (% of 25 L2 Folds)")
    ax.set_title("Top-15 Features by Mean L2 Top-10 Selection Frequency", fontweight="bold", pad=10)
    save_both(fig, out_dir / "fig_c_feature_selection_frequency")


def main():
    parser = argparse.ArgumentParser()
    base = Path(__file__).resolve().parents[1]
    parser.add_argument("--results-csv", type=Path, default=base / "results_per_fold.csv")
    parser.add_argument("--sanity-json", type=Path, default=base / "sanity_checks.json")
    parser.add_argument("--out-dir", type=Path, default=base / "figures")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    df_folds = pd.read_csv(args.results_csv)
    sanity = json.loads(args.sanity_json.read_text(encoding="utf-8"))

    plot_paired_slope(df_folds, args.out_dir)
    plot_stability_all_models(sanity, args.out_dir)
    plot_feature_frequencies(sanity, args.out_dir)


if __name__ == "__main__":
    main()
