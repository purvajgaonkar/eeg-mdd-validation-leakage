# Ablation & License Verification Summary (`SUMMARY2.md`)

## 1. Files Created / Updated

- `repo/scripts/run_ablations.py` — Deterministic (`seed=42`) L2 ablation suite reusing `repo/fold_indices.json` (`5 repeats × 5 folds`, all `4` classifiers, `2,000` stratified subject-level bootstrap resamples).
- `repo/results_ablation_per_fold.csv` — `500` raw per-fold rows (`5` conditions × `4` models × `25` folds); `Original_L2` verified bit-identical to `repo/results_per_fold.csv`.
- `repo/ABLATION.md` — Full comparison table (fold mean ± SD and subject-bootstrap 95% CIs for Balanced Accuracy and AUROC), matched-subset balance tests, and within-class Spearman check table.
- `repo/logs/ablations_run.log` — Raw execution log (`365.8 s`).
- `repo/README.md` — Updated with the Figshare license finding (`API license: null` vs. draft `CC-BY-4.0`) and `run_ablations.py` documentation.
- `repo/scripts/run_all.py` — Updated one-command pipeline to include `run_ablations.py`.

---

## 2. Key Ablation Findings (Honest Reporting, Good & Bad)

1. **Removing Gamma (`30–45 Hz`) and FAA (`76` features vs. `98`) hurts accuracy by `5.1–7.1` pp:** L2 Balanced Accuracy drops from `84.97–87.98%` to `79.88–80.91%` (OOF AUROC `0.875–0.882`), showing that Gamma/FAA carry meaningful discriminative information (potentially including subtle myogenic/EMG differences alongside neural gamma), while `~80–81%` balanced accuracy remains in Delta–Beta (`0.5–30 Hz`) alone.
2. **Adding the 3 metadata variables (`101` features) barely changes L2 performance (`86.11–88.08%`, OOF AUROC `0.934–0.953`):** Gains range from `-1.07` pp (`RF`) to `+1.34` pp (`LR`), indicating EEG spectral features already dominate metadata in the combined feature space.
3. **Training-fold OLS residualisation reduces L2 performance (`76.41–79.81%`, OOF AUROC `0.860–0.888`):** Linearly removing `duration_s`, `n_rejected_epochs`, and `n_clean_epochs` strictly inside each training fold drops accuracy by `6.7–9.1` pp—demonstrating that part of the raw L2 score overlaps linearly with recording-duration/artefact differences, yet substantial EEG discriminative signal (`~80%` BAcc, `~0.89` AUROC for MLP) persists. Note that residualisation also induces a positive within-MDD correlation with `n_clean_epochs` (`RBF-SVM ρ = +0.393, p = 0.032`).
4. **Metadata-matched subset (`N = 51`: `27` MDD / `24` HC, `3,060` epochs) preserves most L2 accuracy (`83.16–85.73%`, OOF AUROC `0.898–0.926`):** Restricting to the overlapping range (`292.0 ≤ duration_s ≤ 303.0` and `60 ≤ n_clean_epochs ≤ 75`) reduces accuracy by only `~1.8–2.4` pp, though non-parametric rank tests still show mild residual differences within the matched window (`MW-U p = 0.0146–0.0278`).
5. **Within-class check passes cleanly on `Original_L2`:** Across all `24` tests (`4` models × `2` classes × `3` metadata vars), **zero** within-class Spearman correlations between subject OOF predicted probability and metadata reach significance (`|ρ| ≤ 0.262`, all `p ≥ 0.178`), showing the original EEG classifiers are not acting as within-group proxies for duration or artefact count.

---

## 3. Dataset License Finding

- Querying `https://api.figshare.com/v2/articles/4244171` (`v1` and `v2`) returns `is_public: true` and `license: {"value": null, "name": null, "url": null}`. The `CC-BY-4.0` tag previously cited in the draft manuscript Ethics statement is **not** confirmed in Figshare's API metadata and should be corrected to *"publicly available, de-identified Figshare dataset (article 4244171)"* unless verified on the web UI in a browser.
