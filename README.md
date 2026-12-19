# Beyond Patient-versus-Control: Validation, Data Leakage, and Explainability in EEG Mental-Health AI

Camera-ready reproducibility package for the empirical EEG benchmark on the public **Mumtaz et al. (2016)** Major Depressive Disorder (MDD) vs. Healthy Controls resting-state EEG dataset.

> **Repository & Archive Placeholders (replace upon camera-ready release):**
> - **GitHub URL:** `https://github.com/<OWNER>/<REPO_PLACEHOLDER>`
> - **Zenodo Archive URL:** `https://zenodo.org/records/<ZENODO_RECORD_ID_PLACEHOLDER>`
> - **Code DOI:** `10.5281/zenodo.<ZENODO_DOI_PLACEHOLDER>`

---

## Dataset & License Notice

- **Raw EEG files are NOT included in this repository.** All `.edf` recordings are fetched directly from Figshare at runtime.
- **Dataset:** Mumtaz, W. (2016). *MDD Patients and Healthy Controls EEG Data (New)*. Figshare Dataset (Article ID `4244171`). DOI: `https://doi.org/10.6084/m9.figshare.4244171.v2`.
- **Dataset License (verified via Figshare REST API — discrepancy flagged):** Querying `https://api.figshare.com/v2/articles/4244171` (both `v1` and `v2`) returns `is_public: true` and `license: {"value": null, "name": null, "url": null}`, meaning no explicit Creative Commons license tag (such as `CC-BY-4.0`) is populated in the Figshare API metadata. Although the pre-camera-ready manuscript Ethics statement previously cited `CC-BY-4.0`, that license tag could not be confirmed from the Figshare API (and the HTML landing page returned HTTP `202` WAF challenge to non-browser clients). The camera-ready Ethics statement should therefore describe the dataset simply as a *publicly available, de-identified Figshare dataset (article 4244171)* without asserting `CC-BY-4.0` unless verified manually in a browser. Users must verify reuse terms directly on `https://figshare.com/articles/dataset/EEG_Data_New/4244171` before redistribution.
- **Unavailable Upstream Files (HTTP 404):** Out of `64` Eyes-Closed (`EC`) `.edf` files listed in Figshare article `4244171` (`34` MDD, `30` Healthy Controls), `6` files consistently return `HTTP 404` with empty server-side `computed_md5` checksums and are excluded and logged in `logs/download_log.json`:
  - `H S12 EC.edf`
  - `H S18 EC.edf`
  - `MDD S4 EC.edf`
  - `MDD S8 EC.edf`
  - `MDD S12 EC.edf`
  - `MDD S16  EC.edf`
- **Verified Cohort:** All remaining `58` files (`30` MDD, `28` Healthy Controls) pass byte-size and MD5 verification, yielding `3,448` clean 4-s epochs (`1,768` MDD, `1,680` HC; `98` spectral + FAA features).

---

## One-Command Reproducibility

```bash
python -m pip install -r requirements.txt
python scripts/run_all.py
```

`scripts/run_all.py` executes the complete pipeline end-to-end with fixed seed `42`:
1. `scripts/download_data.py` — Downloads Eyes-Closed `.edf` files from Figshare `4244171`, verifies byte sizes and MD5 checksums, and logs the 6 `HTTP 404` files to `logs/download_log.json`.
2. `scripts/run_camera_ready.py` — Runs strict per-subject preprocessing, verifies runtime train/test subject assertions for L0 and L2, exports `fold_indices.json`, runs all 4 classifiers (`Logistic Regression`, `Random Forest`, `RBF-SVM`, `MLP`) across 25 folds (`5 repeats × 5 folds`), generates `results_per_fold.csv`, `RECONCILIATION.md`, `stats_table.csv`, `STATS.md`, and `sanity_checks.json` (100 subject-level permutations, confound-only baseline, and 4-model permutation stability).
3. `scripts/make_camera_ready_figures.py` — Renders all publication figures (`300 DPI PNG` + vector `PDF`, colorblind-safe and grayscale-readable) in `figures/`:
   - **`fig_a_paired_slope_l0_l2.{png,pdf}`:** *Evaluating across unseen participants (L2) instead of pooled epochs (L0) drops balanced accuracy by 9.5–11.2 percentage points and exposes wide subject-to-subject variance across all four classifiers.*
   - **`fig_b_stability_all_models.{png,pdf}`:** *Across all four classifiers under subject-wise L2 validation, held-out permutation feature rankings beat label-permuted baselines yet remain modestly consistent across folds (Top-10 Jaccard 0.16–0.21; Spearman ρ 0.16–0.28).*
   - **`fig_c_feature_selection_frequency.{png,pdf}`:** *Fronto-temporal slow-wave and posterior/prefrontal alpha-gamma features recur most often across folds, though no single EEG feature exceeds 80% Top-10 consensus in any classifier.*
4. `scripts/run_ablations.py` — Runs the 5 deterministic L2 confound/feature ablations (`No Gamma & No FAA`, `EEG + Metadata`, `Train-Only Residualised EEG`, `Metadata-Matched Subset N=51`, and `Within-Class Spearman Checks`) using `fold_indices.json`, writing `results_ablation_per_fold.csv` and `ABLATION.md`.

---

## Repository Structure

```text
repo/
├── ABLATION.md                            # L2 confound & feature ablation results (Ablations 1-5)
├── AUDIT.md                               # Line-by-line leakage & preprocessing audit
├── LICENSE                                # MIT License for analysis & plotting code
├── README.md                              # This file
├── RECONCILIATION.md                      # Exact comparison vs. paper Table 3 (52 checks)
├── STATS.md                               # Nadeau-Bengio & subject-bootstrap inference summary
├── SUMMARY.md                             # Camera-ready Phase 1 verification summary
├── SUMMARY2.md                            # Camera-ready Phase 2 ablation & license summary
├── fold_indices.json                      # Exact L0/L2 fold splits, epoch->subject map, seed=42
├── requirements.txt                       # Pinned Python package versions
├── results_ablation_per_fold.csv          # 500 per-fold rows across Original L2 & Ablations 1-4
├── results_per_fold.csv                   # 200 per-fold evaluation rows (4 models x 2 splits x 25 folds)
├── sanity_checks.json                     # 100-perm null, confound baseline, 4-model stability
├── stats_table.csv                        # Corrected resampled t-tests, subject-bootstrap CIs, Hedges' g_z
├── figures/
│   ├── fig_a_paired_slope_l0_l2.{png,pdf}
│   ├── fig_b_stability_all_models.{png,pdf}
│   └── fig_c_feature_selection_frequency.{png,pdf}
├── logs/
│   ├── ablations_run.log
│   ├── download_log.json
│   └── camera_ready_run.log
└── scripts/
    ├── download_data.py
    ├── run_camera_ready.py
    ├── run_ablations.py
    ├── make_camera_ready_figures.py
    └── run_all.py
```

---

## Code License

All code in this repository is released under the **MIT License** (see `LICENSE`).
