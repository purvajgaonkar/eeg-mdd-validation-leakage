import os
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import json
from pathlib import Path
import sys
import time
import warnings

from joblib import Parallel, delayed
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr, ttest_ind
from sklearn.linear_model import LinearRegression
from sklearn.metrics import balanced_accuracy_score, brier_score_loss, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_camera_ready as rcr

warnings.filterwarnings("ignore", category=RuntimeWarning)
RANDOM_STATE = 42


def subject_bootstrap_ci(oof_records, mdd_subjs, hc_subjs, n_boot=2000, seed=RANDOM_STATE):
    subj_oof = {}
    for sid, yt, yp, yhat in oof_records:
        subj_oof.setdefault(sid, {"y_true": [], "y_prob": [], "y_pred": []})
        subj_oof[sid]["y_true"].append(yt)
        subj_oof[sid]["y_prob"].append(yp)
        subj_oof[sid]["y_pred"].append(yhat)
    for sid in subj_oof:
        subj_oof[sid]["y_true"] = np.array(subj_oof[sid]["y_true"], dtype=int)
        subj_oof[sid]["y_prob"] = np.array(subj_oof[sid]["y_prob"], dtype=float)
        subj_oof[sid]["y_pred"] = np.array(subj_oof[sid]["y_pred"], dtype=int)

    all_yt = np.concatenate([subj_oof[s]["y_true"] for s in mdd_subjs + hc_subjs])
    all_yp = np.concatenate([subj_oof[s]["y_prob"] for s in mdd_subjs + hc_subjs])
    all_yh = np.concatenate([subj_oof[s]["y_pred"] for s in mdd_subjs + hc_subjs])
    oof_bacc = float(balanced_accuracy_score(all_yt, all_yh))
    oof_auroc = float(roc_auc_score(all_yt, all_yp))

    rng = np.random.RandomState(seed)
    boot_bacc, boot_auroc = [], []
    for _ in range(n_boot):
        s_mdd = rng.choice(mdd_subjs, size=len(mdd_subjs), replace=True)
        s_hc = rng.choice(hc_subjs, size=len(hc_subjs), replace=True)
        chosen = list(s_mdd) + list(s_hc)
        byt = np.concatenate([subj_oof[s]["y_true"] for s in chosen])
        byp = np.concatenate([subj_oof[s]["y_prob"] for s in chosen])
        byh = np.concatenate([subj_oof[s]["y_pred"] for s in chosen])
        boot_bacc.append(float(balanced_accuracy_score(byt, byh)))
        boot_auroc.append(float(roc_auc_score(byt, byp)))

    bacc_lo, bacc_hi = np.percentile(boot_bacc, [2.5, 97.5])
    auroc_lo, auroc_hi = np.percentile(boot_auroc, [2.5, 97.5])

    subj_mean_prob = {sid: float(np.mean(subj_oof[sid]["y_prob"])) for sid in subj_oof}
    return {
        "oof_bacc": oof_bacc,
        "bacc_ci95_low": float(bacc_lo),
        "bacc_ci95_high": float(bacc_hi),
        "oof_auroc": oof_auroc,
        "auroc_ci95_low": float(auroc_lo),
        "auroc_ci95_high": float(auroc_hi),
        "subj_mean_prob": subj_mean_prob,
    }


def _eval_one_ablation_model(
    ablation_name, m_name, X_mat, y_vec, groups_vec, l2_folds,
    mdd_subjs, hc_subjs, n_boot, residualise_meta=None
):
    builder = rcr.build_models(RANDOM_STATE, rf_jobs=1)[m_name]
    per_fold_rows = []
    oof_records = []

    for rec in l2_folds:
        rep = int(rec["repeat"])
        fld = int(rec["fold"])
        tr_idx = np.asarray(rec["train_epoch_indices"], dtype=int)
        te_idx = np.asarray(rec["test_epoch_indices"], dtype=int)

        assert set(groups_vec[tr_idx]).isdisjoint(set(groups_vec[te_idx])), (
            f"Subject overlap in {ablation_name} rep={rep} fold={fld}"
        )

        X_tr = X_mat[tr_idx]
        X_te = X_mat[te_idx]

        if residualise_meta is not None:
            tr_subjs = sorted(set(groups_vec[tr_idx].tolist()))
            X_tr_subj_mean = np.vstack([
                X_tr[groups_vec[tr_idx] == sid].mean(axis=0) for sid in tr_subjs
            ])
            M_tr_subj = np.vstack([
                residualise_meta[tr_idx][groups_vec[tr_idx] == sid][0] for sid in tr_subjs
            ])
            reg = LinearRegression()
            reg.fit(M_tr_subj, X_tr_subj_mean)
            X_tr = X_tr - reg.predict(residualise_meta[tr_idx])
            X_te = X_te - reg.predict(residualise_meta[te_idx])

        clf = builder()
        clf.fit(X_tr, y_vec[tr_idx])
        y_pred = clf.predict(X_te)
        y_prob = clf.predict_proba(X_te)[:, 1]

        per_fold_rows.append({
            "ablation": ablation_name,
            "model": m_name,
            "split": "L2",
            "repeat": rep,
            "fold": fld,
            "bal_acc": float(balanced_accuracy_score(y_vec[te_idx], y_pred)),
            "auroc": float(roc_auc_score(y_vec[te_idx], y_prob)),
            "sensitivity": float(recall_score(y_vec[te_idx], y_pred, pos_label=1, zero_division=0)),
            "specificity": float(recall_score(y_vec[te_idx], y_pred, pos_label=0, zero_division=0)),
            "brier": float(brier_score_loss(y_vec[te_idx], y_prob)),
        })

        for pos_i, ep_i in enumerate(te_idx):
            oof_records.append((
                str(groups_vec[ep_i]),
                int(y_vec[ep_i]),
                float(y_prob[pos_i]),
                int(y_pred[pos_i]),
            ))

    boot_stats = subject_bootstrap_ci(oof_records, mdd_subjs, hc_subjs, n_boot, RANDOM_STATE)
    return ablation_name, m_name, per_fold_rows, boot_stats


def main():
    parser = argparse.ArgumentParser(description="Run camera-ready L2 ablations 1-5.")
    default_data = Path(__file__).resolve().parents[2] / "experiment" / "data"
    if not default_data.exists():
        default_data = Path(__file__).resolve().parents[1] / "data"
    parser.add_argument("--data-dir", type=Path, default=default_data)
    parser.add_argument("--repo-dir", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--n-boot", type=int, default=2000)
    args = parser.parse_args()

    t0 = time.time()
    repo_dir = args.repo_dir
    logs_dir = repo_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    log_lines = []

    def log(msg: str):
        print(msg, flush=True)
        log_lines.append(msg)

    fi = json.loads((repo_dir / "fold_indices.json").read_text(encoding="utf-8"))
    l2_folds = [f for f in fi["folds"] if f["split"] == "L2"]
    assert len(l2_folds) == 25

    edf_files = sorted(args.data_dir.glob("*.edf"))
    X_list, y_list, group_list, subject_logs = [], [], [], []
    for path in edf_files:
        subj_id, label = rcr.parse_subject_info(path)
        if subj_id is None:
            continue
        X_subj, meta = rcr.preprocess_and_extract(path, max_epochs=60)
        X_list.append(X_subj)
        y_list.append(np.full(len(X_subj), label, dtype=int))
        group_list.extend([subj_id] * len(X_subj))
        subject_logs.append({"subject_id": subj_id, "label": int(label), "file": path.name, **meta})

    X = np.vstack(X_list)
    y = np.concatenate(y_list)
    groups = np.array(group_list)
    feature_names = rcr.get_feature_names()

    expected_map = fi["epoch_to_subject_map"]
    assert len(expected_map) == len(X)
    for i, rec in enumerate(expected_map):
        assert rec["subject_id"] == groups[i] and rec["label"] == int(y[i]), f"Epoch map mismatch at {i}"
    log(f"Verified exact alignment with fold_indices.json: {len(X)} epochs, {X.shape[1]} features.")

    df_subj = pd.DataFrame(subject_logs).set_index("subject_id")
    meta_cols = ["duration_s", "n_rejected_epochs", "n_clean_epochs"]
    M_epoch = df_subj.loc[groups, meta_cols].to_numpy(dtype=float)

    mdd_subjs_all = sorted([s for s in df_subj.index if df_subj.loc[s, "label"] == 1])
    hc_subjs_all = sorted([s for s in df_subj.index if df_subj.loc[s, "label"] == 0])

    model_names = list(rcr.build_models(RANDOM_STATE, rf_jobs=1).keys())

    # Ablation 1 matrix
    keep_idx_1 = [
        i for i, fname in enumerate(feature_names)
        if (not fname.endswith("_Gamma")) and (not fname.startswith("FAA_"))
    ]
    assert len(keep_idx_1) == 76

    # Ablation 2 matrix
    X_plus_meta = np.hstack([X, M_epoch])

    # Ablation 4 matched subset
    df_s_reset = df_subj.reset_index()
    d_lo = float(max(df_s_reset[df_s_reset.label == 0]["duration_s"].min(), df_s_reset[df_s_reset.label == 1]["duration_s"].min()))
    d_hi = float(min(df_s_reset[df_s_reset.label == 0]["duration_s"].max(), df_s_reset[df_s_reset.label == 1]["duration_s"].max()))
    c_lo = int(max(df_s_reset[df_s_reset.label == 0]["n_clean_epochs"].min(), df_s_reset[df_s_reset.label == 1]["n_clean_epochs"].min()))
    c_hi = int(min(df_s_reset[df_s_reset.label == 0]["n_clean_epochs"].max(), df_s_reset[df_s_reset.label == 1]["n_clean_epochs"].max()))

    matched_subjs = set(
        df_s_reset[
            (df_s_reset["duration_s"] >= d_lo) & (df_s_reset["duration_s"] <= d_hi) &
            (df_s_reset["n_clean_epochs"] >= c_lo) & (df_s_reset["n_clean_epochs"] <= c_hi)
        ]["subject_id"].tolist()
    )
    mdd_matched = sorted([s for s in matched_subjs if df_subj.loc[s, "label"] == 1])
    hc_matched = sorted([s for s in matched_subjs if df_subj.loc[s, "label"] == 0])

    mask_ep = np.array([g in matched_subjs for g in groups], dtype=bool)
    X_sub = X[mask_ep]
    y_sub = y[mask_ep]
    g_sub = groups[mask_ep]

    matched_tests = {}
    df_m = df_s_reset[df_s_reset["subject_id"].isin(matched_subjs)]
    for col in meta_cols:
        mv = df_m[df_m.label == 1][col].to_numpy(dtype=float)
        hv = df_m[df_m.label == 0][col].to_numpy(dtype=float)
        _, wp = ttest_ind(mv, hv, equal_var=False)
        _, mp = mannwhitneyu(mv, hv, alternative="two-sided")
        matched_tests[col] = {
            "mdd_mean": float(mv.mean()), "mdd_sd": float(mv.std(ddof=1)),
            "hc_mean": float(hv.mean()), "hc_sd": float(hv.std(ddof=1)),
            "welch_p": float(wp), "mw_p": float(mp),
        }

    matched_folds = []
    for rep in range(5):
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE + rep)
        for fld_i, (tr_idx, te_idx) in enumerate(sgkf.split(X_sub, y_sub, g_sub), start=1):
            assert set(g_sub[tr_idx]).isdisjoint(set(g_sub[te_idx]))
            matched_folds.append({
                "repeat": rep + 1,
                "fold": fld_i,
                "train_epoch_indices": tr_idx.tolist(),
                "test_epoch_indices": te_idx.tolist(),
            })

    log(
        f"Ablation_4_Matched_Subset: rule duration_s in [{d_lo}, {d_hi}] & n_clean_epochs in [{c_lo}, {c_hi}] "
        f"-> N={len(matched_subjs)} ({len(mdd_matched)} MDD, {len(hc_matched)} HC), {len(X_sub)} epochs."
    )

    jobs = []
    configs = [
        ("Original_L2", X, y, groups, l2_folds, mdd_subjs_all, hc_subjs_all, None),
        ("Ablation_1_NoGamma_NoFAA", X[:, keep_idx_1], y, groups, l2_folds, mdd_subjs_all, hc_subjs_all, None),
        ("Ablation_2_EEG_Plus_Meta", X_plus_meta, y, groups, l2_folds, mdd_subjs_all, hc_subjs_all, None),
        ("Ablation_3_EEG_Residualised", X, y, groups, l2_folds, mdd_subjs_all, hc_subjs_all, M_epoch),
        ("Ablation_4_Matched_Subset", X_sub, y_sub, g_sub, matched_folds, mdd_matched, hc_matched, None),
    ]
    for ab_name, X_m, y_v, g_v, flds, mdd_s, hc_s, res_m in configs:
        for m_name in model_names:
            jobs.append((ab_name, m_name, X_m, y_v, g_v, flds, mdd_s, hc_s, args.n_boot, res_m))

    n_workers = min(10, os.cpu_count() or 4)
    log(f"Executing {len(jobs)} ablation tasks across {n_workers} joblib workers...")

    all_fold_rows = []
    summary_records = {cfg[0]: {} for cfg in configs}
    gen = Parallel(n_jobs=n_workers, return_as="generator")(
        delayed(_eval_one_ablation_model)(*j) for j in jobs
    )
    for done_i, (ab_name, m_name, rows, boot_stats) in enumerate(gen, start=1):
        all_fold_rows.extend(rows)
        summary_records[ab_name][m_name] = boot_stats
        b_mean = np.mean([r["bal_acc"] for r in rows]) * 100.0
        b_sd = np.std([r["bal_acc"] for r in rows], ddof=1) * 100.0
        log(f"  [{done_i}/{len(jobs)}] {ab_name} | {m_name}: BAcc={b_mean:.2f}±{b_sd:.2f}%, AUROC_OOF={boot_stats['oof_auroc']:.3f} ({time.time()-t0:.1f}s)")

    df_all_folds = pd.DataFrame(all_fold_rows)
    # Sort deterministically
    ab_rank = {cfg[0]: idx for idx, cfg in enumerate(configs)}
    m_rank = {m: idx for idx, m in enumerate(model_names)}
    df_all_folds["_ab"] = df_all_folds["ablation"].map(ab_rank)
    df_all_folds["_m"] = df_all_folds["model"].map(m_rank)
    df_all_folds = df_all_folds.sort_values(["_ab", "_m", "repeat", "fold"]).drop(columns=["_ab", "_m"]).reset_index(drop=True)
    df_all_folds.to_csv(repo_dir / "results_ablation_per_fold.csv", index=False)
    log(f"Saved {repo_dir / 'results_ablation_per_fold.csv'} ({len(df_all_folds)} rows)")

    # Verify Original_L2 matches repo/results_per_fold.csv bit-for-bit
    df_ref = pd.read_csv(repo_dir / "results_per_fold.csv")
    for m in model_names:
        a = df_ref[(df_ref["model"] == m) & (df_ref["split"] == "L2")].sort_values(["repeat", "fold"])["bal_acc"].to_numpy()
        b = df_all_folds[(df_all_folds["ablation"] == "Original_L2") & (df_all_folds["model"] == m)].sort_values(["repeat", "fold"])["bal_acc"].to_numpy()
        assert np.allclose(a, b, atol=1e-12), f"Original_L2 mismatch for {m}"
    log("Original_L2 bit-identical match with results_per_fold.csv verified.")

    # Check 5: Within-class Spearman correlation
    log("Running Check 5: Within-class Spearman correlations (Original_L2 and Residualised)...")
    within_class_rows = []
    for tag in ["Original_L2", "Ablation_3_EEG_Residualised"]:
        summ = summary_records[tag]
        for m_name in model_names:
            prob_map = summ[m_name]["subj_mean_prob"]
            for grp_name, sids in [("MDD (N=30)", mdd_subjs_all), ("HC (N=28)", hc_subjs_all)]:
                probs = np.array([prob_map[s] for s in sids], dtype=float)
                for col in meta_cols:
                    mvals = np.array([df_subj.loc[s, col] for s in sids], dtype=float)
                    res_sp = spearmanr(probs, mvals)
                    within_class_rows.append({
                        "source": tag,
                        "model": m_name,
                        "group": grp_name,
                        "metadata": col,
                        "spearman_rho": float(res_sp.statistic),
                        "p_value": float(res_sp.pvalue),
                    })

    ablation_order = [
        ("Original_L2", "Original L2 (98 EEG features, N=58: 30 MDD / 28 HC)"),
        ("Ablation_1_NoGamma_NoFAA", "1. No Gamma & No FAA (76 EEG features, N=58)"),
        ("Ablation_2_EEG_Plus_Meta", "2. EEG + 3 Metadata Features (101 features, N=58)"),
        ("Ablation_3_EEG_Residualised", "3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58)"),
        ("Ablation_4_Matched_Subset", f"4. Metadata-Matched Subset (N={len(matched_subjs)}: {len(mdd_matched)} MDD / {len(hc_matched)} HC, {len(X_sub):,} epochs)"),
    ]

    md = [
        "# Camera-Ready Confound & Feature Ablations (`ABLATION.md`)",
        "",
        "All ablations ran deterministically (`seed=42`, `5 repeats × 5 folds` L2 `StratifiedGroupKFold`, `StandardScaler` fitted strictly inside each training fold). Subject-level 95% CIs use `2,000` stratified subject-bootstrap resamples of pooled out-of-fold predictions.",
        "",
        "## Summary Table (Ablations 1–4 vs. Original L2)",
        "",
        "| Condition | Model | Bal. Acc. Fold Mean ± SD (%) | L2 BAcc OOF [Subj Boot 95% CI] | AUROC Fold Mean ± SD | L2 AUROC OOF [Subj Boot 95% CI] |",
        "| :--- | :--- | :---: | :---: | :---: | :---: |",
    ]

    for ab_key, ab_label in ablation_order:
        for m_name in model_names:
            sub = df_all_folds[(df_all_folds["ablation"] == ab_key) & (df_all_folds["model"] == m_name)]
            b_mean = sub["bal_acc"].mean() * 100.0
            b_sd = sub["bal_acc"].std(ddof=1) * 100.0
            a_mean = sub["auroc"].mean()
            a_sd = sub["auroc"].std(ddof=1)
            sr = summary_records[ab_key][m_name]
            md.append(
                f"| {ab_label} | {m_name} | "
                f"{b_mean:.2f} ± {b_sd:.2f} | "
                f"{sr['oof_bacc']*100:.2f}% [{sr['bacc_ci95_low']*100:.2f}, {sr['bacc_ci95_high']*100:.2f}] | "
                f"{a_mean:.3f} ± {a_sd:.3f} | "
                f"{sr['oof_auroc']:.3f} [{sr['auroc_ci95_low']:.3f}, {sr['auroc_ci95_high']:.3f}] |"
            )

    md.extend([
        "",
        "## Ablation 4 Matching Rule & Residual Confound Check",
        "",
        f"- **Matching rule:** Intersection of MDD (`N=30`: `duration_s` `[180.0, 303.0]`, `n_clean_epochs` `[44, 75]`) and HC (`N=28`: `duration_s` `[292.0, 376.0]`, `n_clean_epochs` `[60, 94]`) ranges -> keep subjects with **`{d_lo:.1f} ≤ duration_s ≤ {d_hi:.1f}`** AND **`{c_lo} ≤ n_clean_epochs ≤ {c_hi}`**.",
        f"- **Matched sample size:** **`N = {len(matched_subjs)}`** (`{len(mdd_matched)}` MDD, `{len(hc_matched)}` HC; `{len(X_sub):,}` epochs).",
        f"- **Covariate balance inside matched subset:** "
        f"`duration_s`: MDD `{matched_tests['duration_s']['mdd_mean']:.2f}±{matched_tests['duration_s']['mdd_sd']:.2f}` vs. HC `{matched_tests['duration_s']['hc_mean']:.2f}±{matched_tests['duration_s']['hc_sd']:.2f}` (Welch `p={matched_tests['duration_s']['welch_p']:.4f}`, MW-U `p={matched_tests['duration_s']['mw_p']:.4f}`); "
        f"`n_rejected_epochs`: MDD `{matched_tests['n_rejected_epochs']['mdd_mean']:.2f}±{matched_tests['n_rejected_epochs']['mdd_sd']:.2f}` vs. HC `{matched_tests['n_rejected_epochs']['hc_mean']:.2f}±{matched_tests['n_rejected_epochs']['hc_sd']:.2f}` (Welch `p={matched_tests['n_rejected_epochs']['welch_p']:.4f}`, MW-U `p={matched_tests['n_rejected_epochs']['mw_p']:.4f}`); "
        f"`n_clean_epochs`: MDD `{matched_tests['n_clean_epochs']['mdd_mean']:.2f}±{matched_tests['n_clean_epochs']['mdd_sd']:.2f}` vs. HC `{matched_tests['n_clean_epochs']['hc_mean']:.2f}±{matched_tests['n_clean_epochs']['hc_sd']:.2f}` (Welch `p={matched_tests['n_clean_epochs']['welch_p']:.4f}`, MW-U `p={matched_tests['n_clean_epochs']['mw_p']:.4f}`).",
        "",
        "## Check 5: Within-Class Spearman Correlation (Subject OOF Predicted Probability vs. Metadata)",
        "",
        "| Source | Model | Group | `duration_s` ρ (p) | `n_rejected_epochs` ρ (p) | `n_clean_epochs` ρ (p) |",
        "| :--- | :--- | :--- | :---: | :---: | :---: |",
    ])

    df_wc = pd.DataFrame(within_class_rows)
    for tag in ["Original_L2", "Ablation_3_EEG_Residualised"]:
        for m_name in model_names:
            for grp_name in ["MDD (N=30)", "HC (N=28)"]:
                sub_w = df_wc[(df_wc["source"] == tag) & (df_wc["model"] == m_name) & (df_wc["group"] == grp_name)]
                vals = {rw["metadata"]: f"{rw['spearman_rho']:+.3f} ({rw['p_value']:.3f})" for _, rw in sub_w.iterrows()}
                md.append(
                    f"| {tag} | {m_name} | {grp_name} | {vals['duration_s']} | {vals['n_rejected_epochs']} | {vals['n_clean_epochs']} |"
                )

    (repo_dir / "ABLATION.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    log(f"Saved {repo_dir / 'ABLATION.md'} in {time.time()-t0:.1f}s")
    (logs_dir / "ablations_run.log").write_text("\n".join(log_lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
