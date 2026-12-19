# Camera-Ready Confound & Feature Ablations (`ABLATION.md`)

All ablations ran deterministically (`seed=42`, `5 repeats × 5 folds` L2 `StratifiedGroupKFold`, `StandardScaler` fitted strictly inside each training fold). Subject-level 95% CIs use `2,000` stratified subject-bootstrap resamples of pooled out-of-fold predictions.

## Summary Table (Ablations 1–4 vs. Original L2)

| Condition | Model | Bal. Acc. Fold Mean ± SD (%) | L2 BAcc OOF [Subj Boot 95% CI] | AUROC Fold Mean ± SD | L2 AUROC OOF [Subj Boot 95% CI] |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Original L2 (98 EEG features, N=58: 30 MDD / 28 HC) | Logistic Regression | 84.97 ± 7.40 | 84.90% [78.44, 90.74] | 0.925 ± 0.068 | 0.917 [0.852, 0.968] |
| Original L2 (98 EEG features, N=58: 30 MDD / 28 HC) | Random Forest | 87.18 ± 5.67 | 86.97% [80.49, 92.90] | 0.945 ± 0.045 | 0.935 [0.880, 0.979] |
| Original L2 (98 EEG features, N=58: 30 MDD / 28 HC) | RBF-SVM | 86.22 ± 6.33 | 86.08% [79.84, 91.88] | 0.927 ± 0.060 | 0.921 [0.859, 0.972] |
| Original L2 (98 EEG features, N=58: 30 MDD / 28 HC) | MLP | 87.98 ± 6.72 | 87.85% [81.89, 93.30] | 0.950 ± 0.051 | 0.943 [0.895, 0.981] |
| 1. No Gamma & No FAA (76 EEG features, N=58) | Logistic Regression | 79.88 ± 7.59 | 79.71% [73.05, 86.53] | 0.891 ± 0.074 | 0.882 [0.815, 0.943] |
| 1. No Gamma & No FAA (76 EEG features, N=58) | Random Forest | 80.91 ± 6.47 | 80.53% [73.46, 87.48] | 0.896 ± 0.065 | 0.881 [0.804, 0.948] |
| 1. No Gamma & No FAA (76 EEG features, N=58) | RBF-SVM | 80.89 ± 5.98 | 80.55% [73.82, 87.08] | 0.884 ± 0.061 | 0.875 [0.802, 0.939] |
| 1. No Gamma & No FAA (76 EEG features, N=58) | MLP | 80.87 ± 6.76 | 80.45% [73.43, 87.32] | 0.893 ± 0.070 | 0.881 [0.805, 0.945] |
| 2. EEG + 3 Metadata Features (101 features, N=58) | Logistic Regression | 86.31 ± 7.41 | 86.11% [79.15, 92.42] | 0.945 ± 0.054 | 0.936 [0.884, 0.977] |
| 2. EEG + 3 Metadata Features (101 features, N=58) | Random Forest | 86.11 ± 5.97 | 85.97% [78.84, 92.66] | 0.945 ± 0.042 | 0.934 [0.876, 0.979] |
| 2. EEG + 3 Metadata Features (101 features, N=58) | RBF-SVM | 87.26 ± 7.49 | 87.01% [80.32, 93.15] | 0.937 ± 0.061 | 0.935 [0.881, 0.977] |
| 2. EEG + 3 Metadata Features (101 features, N=58) | MLP | 88.08 ± 6.72 | 87.79% [81.33, 93.71] | 0.961 ± 0.041 | 0.953 [0.909, 0.985] |
| 3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58) | Logistic Regression | 76.41 ± 11.39 | 76.63% [68.85, 83.80] | 0.862 ± 0.101 | 0.860 [0.778, 0.925] |
| 3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58) | Random Forest | 78.12 ± 6.61 | 77.97% [71.03, 85.10] | 0.891 ± 0.061 | 0.882 [0.817, 0.939] |
| 3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58) | RBF-SVM | 79.48 ± 6.31 | 79.50% [72.87, 85.82] | 0.875 ± 0.067 | 0.868 [0.794, 0.930] |
| 3. EEG Residualised on Metadata (train-only OLS, 98 features, N=58) | MLP | 79.81 ± 7.27 | 79.76% [72.88, 86.08] | 0.899 ± 0.066 | 0.888 [0.824, 0.942] |
| 4. Metadata-Matched Subset (N=51: 27 MDD / 24 HC, 3,060 epochs) | Logistic Regression | 83.16 ± 7.52 | 83.04% [75.60, 89.87] | 0.914 ± 0.071 | 0.900 [0.824, 0.960] |
| 4. Metadata-Matched Subset (N=51: 27 MDD / 24 HC, 3,060 epochs) | Random Forest | 84.74 ± 8.38 | 84.60% [76.80, 91.47] | 0.925 ± 0.068 | 0.918 [0.848, 0.970] |
| 4. Metadata-Matched Subset (N=51: 27 MDD / 24 HC, 3,060 epochs) | RBF-SVM | 84.35 ± 8.25 | 84.26% [77.04, 91.01] | 0.906 ± 0.079 | 0.898 [0.824, 0.959] |
| 4. Metadata-Matched Subset (N=51: 27 MDD / 24 HC, 3,060 epochs) | MLP | 85.73 ± 8.16 | 85.63% [78.30, 92.16] | 0.932 ± 0.061 | 0.926 [0.867, 0.973] |

## Ablation 4 Matching Rule & Residual Confound Check

- **Matching rule:** Intersection of MDD (`N=30`: `duration_s` `[180.0, 303.0]`, `n_clean_epochs` `[44, 75]`) and HC (`N=28`: `duration_s` `[292.0, 376.0]`, `n_clean_epochs` `[60, 94]`) ranges -> keep subjects with **`292.0 ≤ duration_s ≤ 303.0`** AND **`60 ≤ n_clean_epochs ≤ 75`**.
- **Matched sample size:** **`N = 51`** (`27` MDD, `24` HC; `3,060` epochs).
- **Covariate balance inside matched subset:** `duration_s`: MDD `299.85±1.56` vs. HC `300.62±2.10` (Welch `p=0.1474`, MW-U `p=0.0161`); `n_rejected_epochs`: MDD `3.04±3.18` vs. HC `1.33±3.07` (Welch `p=0.0577`, MW-U `p=0.0278`); `n_clean_epochs`: MDD `71.63±3.28` vs. HC `73.54±3.08` (Welch `p=0.0369`, MW-U `p=0.0146`).

## Check 5: Within-Class Spearman Correlation (Subject OOF Predicted Probability vs. Metadata)

| Source | Model | Group | `duration_s` ρ (p) | `n_rejected_epochs` ρ (p) | `n_clean_epochs` ρ (p) |
| :--- | :--- | :--- | :---: | :---: | :---: |
| Original_L2 | Logistic Regression | MDD (N=30) | -0.152 (0.422) | -0.067 (0.724) | +0.053 (0.781) |
| Original_L2 | Logistic Regression | HC (N=28) | -0.159 (0.420) | -0.081 (0.682) | +0.099 (0.616) |
| Original_L2 | Random Forest | MDD (N=30) | +0.032 (0.868) | -0.017 (0.928) | +0.149 (0.431) |
| Original_L2 | Random Forest | HC (N=28) | -0.181 (0.357) | +0.044 (0.822) | -0.054 (0.787) |
| Original_L2 | RBF-SVM | MDD (N=30) | -0.144 (0.449) | -0.062 (0.745) | +0.138 (0.466) |
| Original_L2 | RBF-SVM | HC (N=28) | -0.255 (0.191) | +0.096 (0.629) | -0.073 (0.710) |
| Original_L2 | MLP | MDD (N=30) | -0.242 (0.197) | +0.021 (0.912) | -0.007 (0.973) |
| Original_L2 | MLP | HC (N=28) | -0.262 (0.178) | +0.093 (0.637) | -0.054 (0.784) |
| Ablation_3_EEG_Residualised | Logistic Regression | MDD (N=30) | -0.094 (0.621) | -0.170 (0.370) | +0.334 (0.072) |
| Ablation_3_EEG_Residualised | Logistic Regression | HC (N=28) | +0.130 (0.509) | -0.162 (0.410) | +0.263 (0.177) |
| Ablation_3_EEG_Residualised | Random Forest | MDD (N=30) | -0.124 (0.516) | -0.173 (0.360) | +0.342 (0.065) |
| Ablation_3_EEG_Residualised | Random Forest | HC (N=28) | -0.010 (0.959) | +0.005 (0.978) | -0.032 (0.872) |
| Ablation_3_EEG_Residualised | RBF-SVM | MDD (N=30) | -0.181 (0.340) | -0.160 (0.400) | +0.393 (0.032) |
| Ablation_3_EEG_Residualised | RBF-SVM | HC (N=28) | -0.025 (0.900) | -0.034 (0.863) | +0.062 (0.754) |
| Ablation_3_EEG_Residualised | MLP | MDD (N=30) | -0.246 (0.189) | -0.100 (0.598) | +0.285 (0.127) |
| Ablation_3_EEG_Residualised | MLP | HC (N=28) | +0.013 (0.949) | +0.011 (0.954) | +0.077 (0.697) |
