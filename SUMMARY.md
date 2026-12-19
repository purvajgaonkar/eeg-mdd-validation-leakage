# Camera-Ready Audit & Reproducibility Summary (`SUMMARY.md`)

## 1. Deliverable Files

All reproducibility artifacts are organized in `repo/` (raw `.edf` EEG recordings are excluded from the repository and fetched via `scripts/download_data.py`):

- **Audit, Reconciliation, Stats & Docs:**
  - `repo/AUDIT.md` — Line-by-line audit of `experiment/run_experiment.py` and `experiment/download_data.py` (scaler scoping, fixed preprocessing, deterministic epoch cap, runtime assertions, and issues).
  - `repo/RECONCILIATION.md` — 52-row comparison of regenerated L0/L2 metrics against Table 3 of the accepted paper.
  - `repo/STATS.md` & `repo/stats_table.csv` — Nadeau–Bengio corrected resampled t-tests (`df = 24`), stratified subject-level bootstrap 95% CIs (`2,000` resamples), and Hedges' $g_z$ effect sizes with effective-sample CIs.
  - `repo/README.md` — One-command reproduction instructions, placeholder GitHub/Zenodo/DOI links, Figshare license check, and the 6 `HTTP 404` upstream file exclusions.
  - `repo/LICENSE` — MIT License for repository code; `repo/requirements.txt` — pinned Python package versions.
- **Data Splits, Results & Logs:**
  - `repo/fold_indices.json` — Seed (`42`), epoch-to-subject mapping (`3,448` epochs / `58` subjects), subject metadata, and all `50` L0/L2 fold indices with overlap checks.
  - `repo/results_per_fold.csv` — All `200` per-fold rows (`4` models × `2` splits × `5` repeats × `5` folds).
  - `repo/sanity_checks.json` — Raw distributions for Task 5a (`100` subject-level label permutations), Task 5b (confound-only baseline and MDD vs. HC tests), and Task 5c (4-model permutation stability).
  - `repo/logs/download_log.json`, `repo/logs/camera_ready_run.log`, `repo/logs/figures_run.log` — Raw execution and checksum logs.
- **Scripts:**
  - `repo/scripts/download_data.py`, `repo/scripts/run_camera_ready.py`, `repo/scripts/make_camera_ready_figures.py`, `repo/scripts/run_all.py`
- **Publication Figures (300 DPI PNG + vector PDF, colorblind-safe, grayscale-readable):**
  - `repo/figures/fig_a_paired_slope_l0_l2.{png,pdf}` — *Evaluating across unseen participants (L2) instead of pooled epochs (L0) drops balanced accuracy by 9.5–11.2 percentage points and exposes wide subject-to-subject variance across all four classifiers.*
  - `repo/figures/fig_b_stability_all_models.{png,pdf}` — *Across all four classifiers under subject-wise L2 validation, held-out permutation feature rankings beat label-permuted baselines yet remain modestly consistent across folds (Top-10 Jaccard 0.16–0.21; Spearman ρ 0.16–0.28).*
  - `repo/figures/fig_c_feature_selection_frequency.{png,pdf}` — *Fronto-temporal slow-wave and posterior/prefrontal alpha-gamma features recur most often across folds, though no single EEG feature exceeds 80% Top-10 consensus in any classifier.*

---

## 2. Reconciliation vs. Paper Numbers

- **0 mismatches out of 52 comparisons** (`RECONCILIATION.md`): Every regenerated L0/L2 Balanced Accuracy (mean & SD), AUROC, Sensitivity, Specificity, Brier score, and $\Delta$ BAcc across all 4 classifiers matches Table 3 of the accepted paper to `0.00` / `0.000` absolute difference (well within the `0.1` pp / `0.001` AUROC tolerances).
- **100-permutation subject-level L2 null (Task 5a):** Null Balanced Accuracy centered tightly at chance for all 4 models (`LR: 49.48% ± 4.96%`, `RF: 49.72% ± 5.51%`, `RBF-SVM: 50.12% ± 5.58%`, `MLP: 50.04% ± 5.38%`; empirical `p = 0.0099` for all models).
- **4-model L2 permutation stability (Task 5c):**
  - `Logistic Regression`: Real Jaccard `0.206 ± 0.116` (`95% CI [0.193, 0.219]`) vs. Perm `0.107 ± 0.080`; Real $\rho$ `0.281 ± 0.134` (`[0.266, 0.296]`) vs. Perm `0.134 ± 0.145`.
  - `Random Forest`: Real Jaccard `0.185 ± 0.135` (`[0.169, 0.200]`) vs. Perm `0.103 ± 0.067`; Real $\rho$ `0.225 ± 0.148` (`[0.208, 0.242]`) vs. Perm `0.077 ± 0.109`.
  - `RBF-SVM`: Real Jaccard `0.159 ± 0.099` (`[0.148, 0.171]`) vs. Perm `0.097 ± 0.083`; Real $\rho$ `0.161 ± 0.150` (`[0.144, 0.178]`) vs. Perm `0.097 ± 0.134`.
  - `MLP`: Real Jaccard `0.169 ± 0.110` (`[0.157, 0.182]`) vs. Perm `0.083 ± 0.076`; Real $\rho$ `0.167 ± 0.155` (`[0.150, 0.185]`) vs. Perm `0.074 ± 0.126`.

---

## 3. Leakage Issues, Statistical Corrections & Confounds Found

1. **No train-test feature/scaler leakage in the pipeline:** `StandardScaler` is fitted strictly inside each training fold, preprocessing uses fixed subject-independent parameters, and L2 has `0` subject overlap across all `25` folds (verified by runtime assertions). An explicit assertion verifying subject mixing in all `25` L0 folds was missing in the original script and has been added.
2. **Overstated naive p-values corrected (`STATS.md`):** Replacing the naive `25`-fold Wilcoxon test (`p = 5.96e-08`) with the **Nadeau–Bengio corrected resampled t-test** (`df = 24`, variance factor `0.2902`) yields honest, still-significant p-values (`t_NB = 2.53–3.18`, `p_NB = 0.0040–0.0183`). Stratified subject-level bootstrap (`B = 2,000`) confirms wide subject-level uncertainty (`MLP` L2 BAcc `87.85%`, 95% CI `[81.77%, 93.08%]`; AUROC `0.943`, `[0.898, 0.980]`).
3. **Significant recording-quality/duration confound discovered (`Task 5b`):** Across the `58` valid subjects, MDD and HC differ significantly in `duration_s` (`MDD 294.00 ± 24.12 s` vs. `HC 305.82 ± 17.43 s`; Welch `p = 0.0362`, Mann–Whitney U `p = 0.0018`), `n_rejected_epochs` (`MDD 3.80 ± 5.99` vs. `HC 1.25 ± 2.89`; Welch `p = 0.0430`, MW-U `p = 0.0143`), and `n_clean_epochs` (`MDD 69.40 ± 7.86` vs. `HC 74.93 ± 5.29`; Welch `p = 0.0027`, MW-U `p = 0.0004`). Using **only** these 3 metadata/quality counts under L2 yields **`64.06–68.28%` balanced accuracy** (`LR: 68.28% ± 11.31%`, AUROC `0.772`; `RBF-SVM: 66.34% ± 9.49%`, AUROC `0.736`; `MLP: 65.12% ± 11.52%`, AUROC `0.704`; `RF: 64.06% ± 13.52%`, AUROC `0.713`). While our 60-epoch cap blocks raw epoch-count imbalance, recording duration and artefact burden remain real cohort confounds in this dataset.
4. **Upstream Figshare metadata notes:** `6` of `64` EC files return `HTTP 404` (`H S12`, `H S18`, `MDD S4`, `MDD S8`, `MDD S12`, `MDD S16`), and the Figshare REST API (`v1`/`v2`) returns `license: null` (`is_public: true`), whereas the draft paper's Ethics statement lists `CC-BY-4.0`.

---

## 4. Incomplete / Scoped Items and Reasons

- **Task 5a permutation scope:** The `100` subject-level label permutations were evaluated over Repeat 1's `5-fold StratifiedGroupKFold (seed=42)` (`500` fold fits per model, testing all `58` subjects out-of-fold per permutation) rather than all `5 repeats × 5 folds` (`2,500` fits/model) to keep end-to-end runtime tractable (`1,813.3 s` total) without altering classifier hyperparameters (`SVC(probability=True)`, `200`-tree RF).
- **Archive placeholders:** GitHub URL, Zenodo URL, and Zenodo DOI in `repo/README.md` are left as marked placeholders until the repository is pushed and archived.
- **Word manuscript text (`Gaonkar_BeyondPatientVsControl_AIMH_Final.docx`):** Per instructions, this camera-ready package audited, re-ran, and reported all findings without silently altering the paper text; the camera-ready manuscript can now be updated directly from `STATS.md`, `sanity_checks.json`, and the new figures/license note if desired.
