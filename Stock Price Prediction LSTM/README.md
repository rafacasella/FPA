# Does an LSTM Beat a Naive Baseline? A Careful Study on Brazilian Oil-Sector Stocks

> **Not investment advice.** This is a methodological study of forecasting models, using public price data. Nothing here is a trading signal or a recommendation.

I built this project a while ago as an LSTM that "predicts" the closing price of four Brazilian oil and energy stocks (PETR4, PRIO3, UGPA3, CSAN3). Looking at it again with more rigor, I found that its headline error numbers could not be trusted, so I rebuilt the evaluation properly. **This repository is that second, stricter look.**

## Key finding

Predicting tomorrow's price as *today's price* beats the original LSTM by a wide margin, and a correctly validated LSTM does no better than that baseline.

| Model (one-day-ahead price, test 2024-06 to 2026-06) | Mean MAPE |
|---|---|
| Naive: tomorrow = today | **1.62%** |
| LSTM on returns, clean validation (5 seeds) | **1.62%** |
| LSTM on prices, original method (5 seeds) | 8.01% (about 5x worse) |
| LSTM on prices, clean validation (5 seeds) | 24.06% (about 15x worse) |

![MAPE by model](results/fig_mape_by_model.png)

The result is consistent across three consecutive test periods (see [rolling-origin](#rolling-origin-evaluation)): the LSTM error is 1.001x to 1.010x the naive error. In every one of the five seeds, early stopping picked **epoch 1**, i.e. the network never learned anything beyond the average return.

## What was wrong with the original approach

| Aspect | Original notebook | This study |
|---|---|---|
| Reference point | None, so the error was uninterpretable | Naive, drift, 20-day moving average and Ridge baselines |
| Early stopping | Monitored the **test set** (`validation_data=test`, `restore_best_weights=True`), so the test set influenced the final model | Separate chronological validation set; the test set is only touched once, at the end |
| Target | Price level, scaled with `MinMaxScaler` | Next-day log return, standardized with training statistics |
| Randomness | One unseeded run | 5 fixed seeds, mean and standard deviation reported |
| Evaluation | One split | One split plus 3 rolling-origin test blocks |
| Data window | `period="10y"` (moves every day) | Fixed dates, 2016-06-01 to 2026-06-01 (2,492 trading days) |
| Claims | "State-of-the-art", "captures seasonality", "supports investment decisions" | Only what the evidence supports |

A model that predicts the price *level* from the previous 60 days will usually produce a curve glued to the real one, just delayed by a day. It looks accurate on a chart and has no predictive value. The zoomed panel below shows exactly that: the corrected LSTM (green) is on top of the naive forecast (dashed), a copy of the actual series shifted by one day.

![Prediction lag](results/fig_prediction_lag.png)

## Method

- **Data:** adjusted closing prices from Yahoo Finance (`auto_adjust=True`) for PETR4.SA, PRIO3.SA, UGPA3.SA and CSAN3.SA. The raw data is **not** committed (Yahoo's terms of use); `python -m src.run baixar` downloads it with fixed dates.
- **Split (chronological):** the last 20% of days is the test set (499 trading days, 2024-06-03 to 2026-06-01, the same period as the original notebook). The last 15% of what comes before it is the validation set, used only to stop training. The rest is training.
- **Features and target:** the previous 60 days of daily log returns of the four stocks; the target is the next-day log return of each stock. The scaler is fit on training returns only. Predicted prices are rebuilt as `P(t-1) * exp(predicted return)`.
- **LSTM:** the same architecture as the original (2 LSTM layers of 50 units, dropout 0.2, 31,404 parameters), Adam, MSE, early stopping on validation loss (patience 10).
- **Baselines:** naive (tomorrow = today), drift (mean training return), 20-day moving average, Ridge regression on the same 60-day window (alpha chosen on validation).
- **Metrics:** MAPE, MAE and RMSE on the price scale, plus direction hit rate. Statistical checks: paired Wilcoxon test on daily absolute percentage errors, and a binomial test for the direction hit rate against 50%.

## Results

|                                    | CSAN3 MAPE (%)   | PETR4 MAPE (%)   | PRIO3 MAPE (%)   | UGPA3 MAPE (%)   | Mean MAPE (%)   | Direction hit (%)   |   Runs |
|:-----------------------------------|:-----------------|:-----------------|:-----------------|:-----------------|:----------------|:--------------------|-------:|
| Naive (tomorrow = today)           | 2.17             | 1.12             | 1.58             | 1.59             | 1.62            | n/a                 |      1 |
| Drift (mean train return)          | 2.18             | 1.12             | 1.60             | 1.59             | 1.62            | 49.9                |      1 |
| 20-day moving average              | 6.47             | 3.51             | 4.37             | 3.99             | 4.58            | 48.3                |      1 |
| Ridge (60 days of returns)         | 2.18             | 1.12             | 1.60             | 1.58             | 1.62            | 50.1                |      1 |
| LSTM on returns (clean validation) | 2.18 ± 0.00      | 1.12 ± 0.00      | 1.60 ± 0.00      | 1.59 ± 0.00      | 1.62 ± 0.00     | 49.1                |      5 |
| LSTM on prices (clean validation)  | 53.60 ± 16.76    | 21.40 ± 5.68     | 8.56 ± 1.67      | 12.68 ± 0.84     | 24.06 ± 2.91    | 47.3                |      5 |
| LSTM on prices (original method)   | 16.35 ± 6.14     | 5.43 ± 1.17      | 4.99 ± 0.43      | 5.26 ± 0.67      | 8.01 ± 1.83     | 48.0                |      5 |

MAPE per stock on the 499-day test period. "±" is the standard deviation across 5 seeds. "Direction hit" is the share of days where the sign of the predicted move matched the actual one (not defined for the naive model, which always predicts no move).

| Stock   |   Wilcoxon p: LSTM(returns) vs naive |   Binomial p: LSTM(returns) direction vs 50% |   Wilcoxon p: LSTM(prices, original) vs naive |
|:--------|-------------------------------------:|---------------------------------------------:|----------------------------------------------:|
| CSAN3   |                              0.00713 |                                        0.06  |                                      5.97e-77 |
| PETR4   |                              0.885   |                                        0.283 |                                      1.76e-72 |
| PRIO3   |                              0.193   |                                        0.531 |                                      6.96e-59 |
| UGPA3   |                              0.33    |                                        0.21  |                                      7.57e-57 |

- **LSTM on returns vs. naive:** the only stock with a detectable difference is CSAN3 (p = 0.007), and there the LSTM is marginally *worse* (2.18% vs. 2.17%). For the other three there is no difference.
- **Direction:** the LSTM guesses the direction about 49% of the days; no stock is significantly different from a coin flip at the 5% level.
- **Original method:** its error is far from the naive one for every stock (p < 1e-50). The original notebook reported 4.1% to 10.5% per stock; reproducing it here gives 5.0% to 16.4% with a large spread across seeds, consistent given slightly different adjusted prices and the seed variance.

### Why the price-level LSTM fails

With a clean validation set, the training period ends before the large rallies of the test period. Prices are scaled with the training maximum, so **100% of the PETR4 test prices and 73% of the UGPA3 prices are above the largest value seen in training** (PETR4: R$ 45.70 in the test vs. R$ 18.22 in training). A network fed with inputs outside the range it was trained on cannot extrapolate, and because all four stocks are inputs to every output, the error spreads to the other stocks too. In the original setup the scaler was fit on more of the history (30% of the PETR4 test prices were out of range instead of 100%) and the test set chose the stopping epoch, which made the numbers look better than a clean evaluation would.

### Why the returns LSTM learns nothing

On returns, the validation loss at epoch 1 (0.376) is the same as the loss of predicting a constant (0.375). Training for more epochs lowers the training loss and raises the validation loss: the model starts memorizing noise.

![Learning curve](results/fig_learning_curve.png)

### Rolling-origin evaluation

To check that this is not an artifact of one test period, I repeated the experiment on three consecutive one-year test blocks, each time training only on data before the block (3 seeds):

|   Block | Test period              |   Naive MAPE (%) |   Ridge MAPE (%) |   LSTM (returns) MAPE (%) |   LSTM / Naive |
|--------:|:-------------------------|-----------------:|-----------------:|--------------------------:|---------------:|
|       1 | 2023-05-30 to 2024-05-29 |            1.356 |            1.361 |                     1.362 |          1.004 |
|       2 | 2024-05-31 to 2025-05-30 |            1.563 |            1.577 |                     1.578 |          1.010 |
|       3 | 2025-06-02 to 2026-06-01 |            1.671 |            1.666 |                     1.672 |          1.001 |

![Rolling origin](results/fig_rolling_origin.png)

## Limitations

- Only past returns of the four stocks are used as inputs. Other information (volume, volatility, oil prices, macro data, news) might change the picture; this study does not claim that no model can ever add value.
- Daily closing prices and one-day-ahead forecasts only; other horizons were not tested.
- Four correlated stocks from one sector, and one architecture (the original one) without hyperparameter search.
- No trading backtest, transaction costs or position sizing. Forecast error is not the same as profitability.
- Yahoo Finance may revise adjusted prices, so re-downloading can change the numbers slightly.

## Reproduce

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m src.run baixar                                # download prices (fixed dates)
python -m src.run treinar --modelo lstm_retornos        # 5 seeds, about 30 s each on CPU
python -m src.run treinar --modelo lstm_precos_original
python -m src.run treinar --modelo lstm_precos_validacao
python -m src.run deslizantes                           # rolling-origin blocks
python -m src.run resumir                               # tables and figures in results/
```

Tests (no network needed):

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests check, among other things, that the validation/test sets are strictly later than training, that an input window never contains its own target, that the scaler only sees training data, that **changing the test period cannot change the training data**, and that the LSTM has the same 31,404 parameters as the original model.

## Project structure

| Path | Purpose |
|---|---|
| `src/config.py` | Dates, split fractions, window, seeds |
| `src/data.py` | Download and validation of prices |
| `src/preprocessing.py` | Chronological split, log returns, scaling and windows without leakage |
| `src/models.py` | LSTM (returns and prices) and baselines |
| `src/metrics.py` | Price-scale metrics, direction hit rate, statistical tests |
| `src/experiment.py`, `src/report.py`, `src/run.py` | Experiments with caching, tables and figures, command line |
| `notebooks/` | Walkthrough of the results |
| `results/` | Aggregated tables and figures |
| `tests/` | Unit tests |

Code identifiers and comments are in Portuguese; documentation and figures are in English.

## Stack

Python · TensorFlow/Keras · scikit-learn · SciPy · Pandas · NumPy · Matplotlib
