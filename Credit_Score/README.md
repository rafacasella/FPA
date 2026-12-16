# Credit Score Regression: What a 79.5% R² Hides

> **Dataset:** a public, synthetic credit table (10,476 rows, 17 columns, score from 12 to 98). Add the link and license of the exact source here: `[dataset page]`. The data is **not** redistributed in this repository; see [Reproduce](#reproduce). The conclusions are about the *method*, not about real customers.

I originally predicted this score with a linear regression and reported an R² of about 79.5%. Revisiting the project, I found that the number was real but did not mean what I thought. This repository is the revised analysis.

## Key findings

1. **The original result reproduces exactly:** R² = 0.7941 on a random 80/20 split, and the example customer scores 54.36.
2. **96.3% of the rows are repeats.** After cleaning, the 10,474 rows contain only **386 distinct profiles** (a profile is a unique combination of all the predictors; the median profile appears 18 times, the most common 180 times). In a random split, 99.8% of the test rows have an identical twin in the training set.
3. **The score is a lookup on one column.** `TEMPO_ULTIMO_EMPREGO_MESES` (months in the last job) has 17 distinct values and the score has 17 distinct values; every tenure value maps to exactly one score, and the mapping is not monotonic. Using tenure alone, as a category, gives **R² = 1.000 and zero error**.
4. **So the straight line is approximating a table.** A linear model on tenure alone explains 54% of the variance; adding all other variables raises it only to 77%. Any model that can bend (splines, trees, boosting) reaches R² of 0.999 to 1.000, even on profiles it has never seen.

![Tenure vs score](results/fig_tenure_score.png)

A perfect score with zero error is not something a real credit-scoring problem produces. Here it shows the dataset is synthetic and rule-generated; in a real project it would be a signal to look for target leakage.

## Results

R² and mean absolute error (MAE) from 5-fold cross-validation repeated 5 times. In the *split by profile* protocol no profile appears on both sides of the split.

| Model | R², random split | R², split by profile | MAE by profile (score points) |
|---|---|---|---|
| Mean baseline | -0.001 | -0.041 ± 0.063 | 24.11 |
| Linear on tenure only (as a number) | 0.577 | 0.543 ± 0.126 | 15.00 |
| Linear, nominals as numbers (original style) | 0.794 | 0.751 ± 0.086 | 9.70 |
| Linear, one-hot | 0.825 | 0.774 ± 0.062 | 9.90 |
| Additive model (splines per variable) | 1.000 | 1.000 ± 0.000 | 0.00 |
| Lookup on tenure only (as a category) | 1.000 | 1.000 ± 0.000 | 0.00 |
| Random forest | 1.000 | 1.000 ± 0.000 | 0.01 |
| Gradient boosting | 1.000 | 1.000 ± 0.000 | 0.01 |

![R² by protocol](results/fig_r2_protocols.png)

The split by profile lowers the linear models by 4 to 5 points of R² and makes the estimate far noisier (± 0.09 instead of ± 0.01), because the real sample size is 386 profiles, not 10,474 customers. Typical error of the linear model: about 10 points on a 12-to-98 scale.

### The duplicated rows

![Duplicates](results/fig_duplicates.png)

Tenure (months) to score: 8 → 12, 9 → 18, 12 → 78, 14 → 40, 15 → 67, 18 → 23, 19 → 45, 22 → 29, 25 → 51, 30 → 34, 48 → 56, 75 → 84, 80 → 73, 90 → 89, 93 → 95, 120 → 62, 150 → 98.

## Issues found in the original notebook

| Issue | Measured effect |
|---|---|
| Heavy duplication (only 386 distinct profiles) with a random split | Test profiles also in training: 99.8%. Linear R² 0.794 (random) vs. 0.751 ± 0.086 (by profile). Tree models would look perfect either way. |
| Scaler refit on the test set (`fit_transform` instead of `transform`), and left in that state before predicting the example customer | Numerically harmless here (R² 0.7941 vs. 0.7941; prediction 54.36 vs. 54.36), only because train and test share the same minimum and maximum. Still a leakage bug. |
| `LabelEncoder` on nominal variables (state, marital status, education...) in a linear model | Imposes an order that does not exist. One-hot encoding gives R² 0.825 vs. 0.794 (random split). The comment in the notebook said "One Hot encoding". |
| `FAIXA_ETARIA` (age band) | Redundant with age; the 1,134 customers older than 60 fell outside the bins and were encoded as their own "nan" class; codes are alphabetical (`31 a 40`=0, `41 a 50`=1, `Até 30`=2, `Maior que 50`=3). |
| Example customer typed by hand with `FAIXA_ETARIA=3` (a 41-year-old, code should be 1) | Prediction 54.36 instead of 53.07 in the same pipeline. |
| Example customer with 16 months of tenure | That value never occurs in the data (the observed values are listed above), so the dataset has no information about it. The corrected pipeline predicts 43.4 and flags the input as unseen. |
| Median imputation computed on the full data before splitting | Affects only 3 rows here; moved into the pipeline, using training data only. |
| No baseline and no error in score points | Added: the mean predictor scores R² ≈ 0 and MAE ≈ 24 points. |
| R² printed as 0.794 and written as "79.5%" | Rounded wrongly; the reproduced value is 0.7941. |
| Stray `from selenium...` import (an IDE auto-import) | Removed; it would break the notebook for anyone without Selenium installed. |

## Method

- **Cleaning:** non-numeric salaries ("SEM DADOS", 3 rows) become missing and are imputed by the training-set median inside each pipeline, with a missing-value indicator. The 2 customers with more than 6 children (42 and 38) are removed, as in the original.
- **Profiles:** a profile identifier is built from all predictors, ignoring the customer code and the score. Folds are made with grouped cross-validation so no profile is on both sides.
- **Models:** mean baseline, linear regression (original-style ordinal encoding and one-hot), additive model with a cubic spline per numeric variable plus one-hot categories (Ridge, alpha 0.001), a lookup on tenure alone, random forest and gradient boosting. All preprocessing lives inside scikit-learn pipelines.
- **Metrics:** R² and MAE in score points; mean and standard deviation across 25 fold evaluations.
- **Prediction for new customers:** `src/predict.py` takes the raw columns (no hand-typed codes) and warns when the tenure value was never seen.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# 1) save the dataset as data/dados_credito.xlsx  (see the note at the top)
python -m src.run                                       # tables and figures in results/
```

Tests (no dataset needed; they use a small synthetic table with the same structure):

```bash
pip install -r requirements-dev.txt
python -m pytest
```

They check the cleaning, the profile identification, that the split by profile never mixes profiles, that imputation uses only training data, that a lookup dataset is solved by a categorical tenure model and not by a linear one, that unseen categories do not break the pipeline, and that unseen tenure values are flagged.

## Limitations

- Synthetic, rule-generated data: nothing here says how a real credit model would behave.
- With 386 distinct profiles the estimates are uncertain; use the standard deviations, not just the means.
- Marital status, region and similar variables should be reviewed for fairness and regulatory limits before use in a real credit model; this study does not assess that.
- No hyperparameter tuning; the goal is to evaluate the approach, not to maximize a score.

## Project structure

| Path | Purpose |
|---|---|
| `src/data.py` | Loading, cleaning, profile identification, duplicate audit |
| `src/features.py` | Preprocessors inside pipelines (ordinal, one-hot, splines, tenure-only) |
| `src/models.py` | Models, random and by-profile evaluation, tenure-to-score map |
| `src/original.py` | Faithful reproduction of the original notebook, to measure each issue |
| `src/predict.py` | Prediction for new customers from raw columns |
| `src/report.py`, `src/run.py` | Figures, tables and command line |
| `notebooks/` | Walkthrough of the results |
| `results/` | Tables and figures |
| `tests/` | Unit tests |

Code identifiers and comments are in Portuguese; documentation and figures are in English.

## Stack

Python · scikit-learn · Pandas · NumPy · Matplotlib
