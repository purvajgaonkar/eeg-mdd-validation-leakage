# Corrected Statistical Inference (`STATS.md`)

Because the `25` folds from `5` repeats of 5-fold CV share overlapping samples, standard paired tests (`p = 5.96e-8`) underestimate variance. Using the **Nadeau–Bengio corrected resampled t-test** (variance inflation factor `1/25 + n_test/n_train = 0.2902`, `df = 24`), the L0−L2 balanced-accuracy leakage penalty remains statistically significant across all models (`t_NB` = 2.53–3.18, `p_NB` = 0.0040–0.0183), though far less extreme than naive p-values. Stratified **subject-level bootstrap** (`2,000` resamples of the `30` MDD and `28` HC participants over pooled out-of-fold L2 predictions) yields wider, correlation-respecting 95% CIs for L2 Balanced Accuracy (e.g., MLP: `87.85%`, 95% CI `[81.77%, 93.08%]`) and L2 AUROC (`0.943`, 95% CI `[0.898, 0.980]`). Paired effect sizes (`Hedges' g_z = 1.32–1.66`) confirm a large leakage penalty even under effective-sample-size (`n_eff = 3.45`) confidence intervals.

| Model | L2 BAcc OOF [Subj Boot 95% CI] | L2 AUROC OOF [Subj Boot 95% CI] | Δ BAcc [NB 95% CI] | NB t (p) | Hedges' g_z [Eff 95% CI] |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Logistic Regression | 84.90% [78.44, 90.74] | 0.917 [0.852, 0.968] | +10.21% [1.88, 18.54] | 2.53 (0.0183) | 1.32 [-0.20, 2.84] |
| Random Forest | 86.97% [80.26, 92.91] | 0.935 [0.879, 0.978] | +9.45% [3.09, 15.81] | 3.07 (0.0053) | 1.60 [-0.08, 3.28] |
| RBF-SVM | 86.08% [79.68, 91.62] | 0.921 [0.858, 0.970] | +11.16% [3.93, 18.39] | 3.18 (0.0040) | 1.66 [-0.05, 3.38] |
| MLP | 87.85% [81.77, 93.08] | 0.943 [0.898, 0.980] | +9.99% [2.43, 17.56] | 2.73 (0.0118) | 1.42 [-0.15, 3.00] |
