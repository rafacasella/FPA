# FP&A and Data Science Portfolio

Six projects that sit between **corporate finance (FP&A)** and **data science**, built with Python and SQL. Three of them are decision-support tools for planning and real-estate development; three are studies in how to evaluate models honestly.

> **No company data.** Every project uses fictional data generated from scratch, or a public dataset. Business figures are simulated, and the methodology and code are mine.

I'm Rafael Casella, a finance professional moving into data. [Portfolio site](https://rafacasella.github.io) · [LinkedIn](https://www.linkedin.com/in/rafael-casella/)

## Projects

| # | Project | What it shows | Stack | |
|---|---|---|---|---|
| 1 | [**Budget planning dashboard**](<Projeto orçamento>) | An annual budget moved from spreadsheets to an automated pipeline: budget vs. actual, cash projection and what-if scenarios (construction delay, sales curve). | Python · Streamlit · Pandas · Plotly · SQLite | [URL_DO_APP](https://fpaorcamento.streamlit.app/) |
| 2 | [**Launch sales curve and feasibility simulator**](<Projeto Curva vendas>) | Sales curve of a new development projected from past launches, a 167-month cash flow, and NPV, IRR and payback with a sensitivity grid. | Python · Streamlit · Pandas · NumPy · Plotly | [URL_DO_APP](https://curvadevendas.streamlit.app/) |
| 3 | [**Revenue schedule and new-launch planning**](<Cronograma de receitas>) | Monthly receipts of a portfolio from 2026 to 2050, gaps without receipts, and simulated launches to fill them. | Python · Streamlit · Pandas · Plotly · SQLite | [URL_DO_APP](https://cronogramareceitas.streamlit.app/) |
| 4 | [**Does an LSTM beat a naive baseline?**](<Stock Price Prediction LSTM>) | A strict re-evaluation of an LSTM on four Brazilian oil stocks: clean validation, baselines, seeds and rolling-origin tests. The corrected LSTM matches the naive forecast (1.62% MAPE); the original approach was about 5x worse. | Python · TensorFlow/Keras · scikit-learn · SciPy | n/a |
| 5 | [**Customer churn: what a logistic regression misses**](Churn) | Held-out evaluation and cross-validation of a churn analysis, SQL exploration, and step effects a linear model cannot describe. | Python · scikit-learn · statsmodels · SQL | n/a |
| 6 | [**Credit score regression: what a 79.5% R² hides**](<Credit Score>) | An audit that found 96% of the rows were repeats and a score that is a lookup on one column; re-evaluated by profile against baselines. | Python · scikit-learn · Pandas | n/a |

## What the projects have in common

- **Evaluation first.** Baselines, held-out data and splits that respect how the data repeats. Projects 4 to 6 are about catching results that look good for the wrong reasons.
- **Reproducible.** Fixed seeds, pinned dependencies, and tests that run without any dataset.
- **Honest about limits.** Each README states what the numbers do and do not show.
- **Privacy by design.** Synthetic data for the planning tools; public datasets are not redistributed, and each README says where to get them.

## Run a project

Each folder is self-contained, with its own README, `requirements.txt` and tests:

```bash
cd "<project folder>"
pip install -r requirements.txt
streamlit run app.py          # projects 1 to 3
python -m pytest              # all projects
```

Projects 4 to 6 have their own commands, described in each README.

## License

Code under the [MIT License](LICENSE). The public datasets used in projects 4 to 6 keep the license of their original sources.
