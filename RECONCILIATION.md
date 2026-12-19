# Table 3 Reconciliation (`RECONCILIATION.md`)

Full from-scratch re-run of all four classifiers (`random_state=42`, 5 repeats × 5 folds = 25 folds each for L0 and L2) compared against **Table 3** of `Gaonkar_BeyondPatientVsControl_AIMH_Final.docx`.

**Tolerances:** `±0.1` percentage point (`0.001`) for Balanced Accuracy / Sensitivity / Specificity / Δ BAcc; `±0.001` for AUROC / Brier.

| Model | Metric | Paper Table 3 | Regenerated | Abs Diff | Status |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Logistic Regression | L0 Bal. Acc. Mean (%) | 95.18 | 95.18 | 0.00 | **MATCH** |
| Logistic Regression | L0 Bal. Acc. SD (%) | 0.74 | 0.74 | 0.00 | **MATCH** |
| Logistic Regression | L0 AUROC | 0.991 | 0.991 | 0.000 | **MATCH** |
| Logistic Regression | L0 Sens. (%) | 95.8 | 95.8 | 0.0 | **MATCH** |
| Logistic Regression | L0 Spec. (%) | 94.6 | 94.6 | 0.0 | **MATCH** |
| Logistic Regression | L0 Brier | 0.037 | 0.037 | 0.000 | **MATCH** |
| Logistic Regression | L2 Bal. Acc. Mean (%) | 84.97 | 84.97 | 0.00 | **MATCH** |
| Logistic Regression | L2 Bal. Acc. SD (%) | 7.40 | 7.40 | 0.00 | **MATCH** |
| Logistic Regression | L2 AUROC | 0.925 | 0.925 | 0.000 | **MATCH** |
| Logistic Regression | L2 Sens. (%) | 85.3 | 85.3 | 0.0 | **MATCH** |
| Logistic Regression | L2 Spec. (%) | 84.6 | 84.6 | 0.0 | **MATCH** |
| Logistic Regression | L2 Brier | 0.123 | 0.123 | 0.000 | **MATCH** |
| Logistic Regression | Delta BAcc (L0 - L2, %) | 10.21 | 10.21 | 0.00 | **MATCH** |
| Random Forest | L0 Bal. Acc. Mean (%) | 96.63 | 96.63 | 0.00 | **MATCH** |
| Random Forest | L0 Bal. Acc. SD (%) | 0.62 | 0.62 | 0.00 | **MATCH** |
| Random Forest | L0 AUROC | 0.995 | 0.995 | 0.000 | **MATCH** |
| Random Forest | L0 Sens. (%) | 97.3 | 97.3 | 0.0 | **MATCH** |
| Random Forest | L0 Spec. (%) | 96.0 | 96.0 | 0.0 | **MATCH** |
| Random Forest | L0 Brier | 0.034 | 0.034 | 0.000 | **MATCH** |
| Random Forest | L2 Bal. Acc. Mean (%) | 87.18 | 87.18 | 0.00 | **MATCH** |
| Random Forest | L2 Bal. Acc. SD (%) | 5.67 | 5.67 | 0.00 | **MATCH** |
| Random Forest | L2 AUROC | 0.945 | 0.945 | 0.000 | **MATCH** |
| Random Forest | L2 Sens. (%) | 89.9 | 89.9 | 0.0 | **MATCH** |
| Random Forest | L2 Spec. (%) | 84.5 | 84.5 | 0.0 | **MATCH** |
| Random Forest | L2 Brier | 0.099 | 0.099 | 0.000 | **MATCH** |
| Random Forest | Delta BAcc (L0 - L2, %) | 9.45 | 9.45 | 0.00 | **MATCH** |
| RBF-SVM | L0 Bal. Acc. Mean (%) | 97.38 | 97.38 | 0.00 | **MATCH** |
| RBF-SVM | L0 Bal. Acc. SD (%) | 0.53 | 0.53 | 0.00 | **MATCH** |
| RBF-SVM | L0 AUROC | 0.997 | 0.997 | 0.000 | **MATCH** |
| RBF-SVM | L0 Sens. (%) | 97.9 | 97.9 | 0.0 | **MATCH** |
| RBF-SVM | L0 Spec. (%) | 96.9 | 96.9 | 0.0 | **MATCH** |
| RBF-SVM | L0 Brier | 0.019 | 0.019 | 0.000 | **MATCH** |
| RBF-SVM | L2 Bal. Acc. Mean (%) | 86.22 | 86.22 | 0.00 | **MATCH** |
| RBF-SVM | L2 Bal. Acc. SD (%) | 6.33 | 6.33 | 0.00 | **MATCH** |
| RBF-SVM | L2 AUROC | 0.927 | 0.927 | 0.000 | **MATCH** |
| RBF-SVM | L2 Sens. (%) | 89.1 | 89.1 | 0.0 | **MATCH** |
| RBF-SVM | L2 Spec. (%) | 83.3 | 83.3 | 0.0 | **MATCH** |
| RBF-SVM | L2 Brier | 0.114 | 0.114 | 0.000 | **MATCH** |
| RBF-SVM | Delta BAcc (L0 - L2, %) | 11.16 | 11.16 | 0.00 | **MATCH** |
| MLP | L0 Bal. Acc. Mean (%) | 97.97 | 97.97 | 0.00 | **MATCH** |
| MLP | L0 Bal. Acc. SD (%) | 0.67 | 0.67 | 0.00 | **MATCH** |
| MLP | L0 AUROC | 0.998 | 0.998 | 0.000 | **MATCH** |
| MLP | L0 Sens. (%) | 98.0 | 98.0 | 0.0 | **MATCH** |
| MLP | L0 Spec. (%) | 98.0 | 98.0 | 0.0 | **MATCH** |
| MLP | L0 Brier | 0.017 | 0.017 | 0.000 | **MATCH** |
| MLP | L2 Bal. Acc. Mean (%) | 87.98 | 87.98 | 0.00 | **MATCH** |
| MLP | L2 Bal. Acc. SD (%) | 6.72 | 6.72 | 0.00 | **MATCH** |
| MLP | L2 AUROC | 0.950 | 0.950 | 0.000 | **MATCH** |
| MLP | L2 Sens. (%) | 90.4 | 90.4 | 0.0 | **MATCH** |
| MLP | L2 Spec. (%) | 85.6 | 85.6 | 0.0 | **MATCH** |
| MLP | L2 Brier | 0.100 | 0.100 | 0.000 | **MATCH** |
| MLP | Delta BAcc (L0 - L2, %) | 9.99 | 9.99 | 0.00 | **MATCH** |

**Summary:** All 52 Table 3 comparisons **MATCH** within tolerance.
