# Leakage & Reproducibility Audit (`AUDIT.md`)

**Target audited:** `experiment/run_experiment.py` (539 lines) and `experiment/download_data.py` (119 lines).  
**Audit rule:** Findings reflect the existing code as written prior to camera-ready additions; nothing was silently modified.

---

## (a) Is `StandardScaler` (and any imputer/selector) fitted only inside each training fold?

**Yes.**

- `experiment/run_experiment.py`, lines `185–207` (`build_models`): Every classifier (`Logistic Regression`, `Random Forest`, `RBF-SVM`, `MLP`) is constructed inside a `sklearn.pipeline.Pipeline` whose first step is `("scaler", StandardScaler())` and second step is `("clf", ...)`.
- `experiment/run_experiment.py`, lines `228–243` (`eval_fold`): Calls `model.fit(X_train, y_train)` strictly on each fold's training slice (`X[tr_idx], y[tr_idx]` at lines `359` for L0, `365` for L2, and `438` for the label-permutation run). Test-fold features (`X[te_idx]`) are transformed solely inside `model.predict(X_test)` (`line 230`), `model.predict_proba(X_test)` (`line 232`), and `permutation_importance(clf, X[te_idx], ...)` (`lines 426–434, 441–449`).
- **Imputers / feature selectors:** None are used anywhere in the pipeline (`0` missing-value imputers, `0` automated feature selectors).

---

## (b) Are filtering, notch, and epoch rejection (`250 µV` peak-to-peak) subject-independent with fixed parameters, not fitted on other subjects?

**Yes.**

- `experiment/run_experiment.py`, lines `287–298`: Recordings are iterated one `.edf` file at a time and passed individually to `preprocess_and_extract(path, max_epochs=60)` (`lines 78–172`) before any cross-subject stacking (`X = np.vstack(X_list)` at `line 300`).
- All preprocessing parameters are hardcoded subject-independent constants:
  - Channel mapping & selection to `STANDARD_19` (`lines 35–42, 59–64, 81–95`).
  - Zero-phase bandpass filter `0.5–45.0 Hz`: `raw.filter(l_freq=0.5, h_freq=45.0, verbose=False)` (`line 97`).
  - Notch filter `50.0 Hz`: `raw.notch_filter(freqs=50.0, verbose=False)` (`line 98`).
  - Sampling rate check/resample to `256.0 Hz`: `lines 99–100`.
  - Unit detection & scaling (`lines 106–109`): Computed per recording using `p95 = float(np.percentile(np.abs(data), 95)) < 0.05` (no cross-subject statistics).
  - Epoch segmentation (`lines 111–117`): Non-overlapping `4.0 s` (`1,024`-sample) windows.
  - Artefact rejection (`lines 120–122`): Fixed peak-to-peak threshold `(ptp <= 250.0).all(axis=1)` applied independently to each epoch of a single subject.
  - Feature extraction (`lines 130–165`): Fixed Welch PSD parameters (`nperseg=512`, `noverlap=256`) and fixed canonical bands (`lines 44–56`).

---

## (c) How were the 60-epoch-per-subject caps chosen (random or deterministic, and seeded)?

**Deterministic prefix slice (not random, not seed-dependent).**

- `experiment/run_experiment.py`, line `127`: `kept_epochs = kept_epochs[:max_epochs]` (`max_epochs=60`, passed from `line 292`).
- After rejecting epochs exceeding `250 µV` peak-to-peak (`line 122`), the script retains the **first 60 chronologically ordered clean epochs** (up to the first `240 s` of artefact-free recording). No random sampling is performed at the epoch-capping step, so the selection is deterministic regardless of random seed.

---

## (d) Runtime assertions & Issues found in the existing code

### Existing runtime assertions
- **L2 subject-separation assertion present (`line 325`):**
  ```python
  assert len(set(groups[tr_idx]) & set(groups[te_idx])) == 0, "Subject leakage detected in L2!"
  ```
- **L0 subject-mixing assertion missing:** `lines 318–319` construct `l0_splits = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=RANDOM_STATE).split(X, y))` without an explicit runtime assertion verifying that subjects appear across both `train` and `test` in every L0 fold.
- In the camera-ready reproducibility script (`repo/scripts/run_camera_ready.py`), explicit runtime assertions are added for **both**:
  1. Every L2 fold has `set(groups[tr_idx]).isdisjoint(set(groups[te_idx]))`.
  2. Every L0 fold has `len(set(groups[tr_idx]) & set(groups[te_idx])) > 0` (explicitly confirming subject mixing).

### Issues / caveats identified during audit
1. **Non-independent repeated-CV hypothesis tests (`lines 374–386`):** `ttest_rel` and `wilcoxon` are called over `n = 25` values from `5 repeats × 5 folds`. Because folds from different repeats share overlapping training/test observations, `25` folds are not independent, inflating effective sample size and overstating significance (e.g., `p = 5.96e-08`). Furthermore, matching fold `i` of L0 (`RepeatedStratifiedKFold` over epochs) with fold `i` of L2 (`StratifiedGroupKFold` over subjects) pairs two unrelated partitions. *Addressed in Task 4 via the Nadeau–Bengio corrected resampled t-test and subject-level bootstrap CIs.*
2. **Missing L0 subject-mixing assertion (`lines 318–319`):** No runtime check asserted that L0 folds actually contained shared subjects across train/test. *Addressed in Task 1d / Task 2.*
3. **Epoch-level test aggregation inside L2 (`lines 363–368`):** L2 metrics (`balanced_accuracy`, `auroc`, etc.) are computed across test-fold *epochs* (`~12` unseen subjects × `~60` epochs/subject per fold), so epochs from the same test subject remain correlated when estimating standard errors. *Addressed in Task 4b via subject-level out-of-fold bootstrap.*
4. **Chronological prefix cap (`line 127`):** Taking `kept_epochs[:60]` uses the earliest 4 minutes of clean EEG per recording and ignores clean epochs later in 5-minute recordings (`180–376 s`). Deterministic and leakage-free, but time-of-recording could matter if drowsiness drifts over a session.
5. **Single permutation in sanity check (`lines 402–407`):** The original script ran only `1` subject-level label permutation (`RANDOM_STATE=42`), rather than a `100`-permutation null distribution, and ran stability only for `MLP` and `Logistic Regression` rather than all 4 models. *Addressed in Task 5.*
6. **Artifacts not saved (`lines 317–368`):** Fold indices, epoch-to-subject mappings, and out-of-fold predictions were not persisted to disk. *Addressed in Tasks 2–3.*
7. **Dead variable (`line 142`):** `alpha_abs_idx = None` is assigned and never read (cosmetic only).
8. **Dataset license metadata mismatch:** The paper's draft Ethics statement cites `CC-BY-4.0`, whereas querying `https://api.figshare.com/v2/articles/4244171` (both `v1` and `v2`) returns `"license": {"value": null, "name": null, "url": null}` (`is_public: true`). Documented transparently in `repo/README.md` and `SUMMARY.md`.
