# From Spreadsheet to Automated Budget Dashboard

> **Demo with synthetic data.** Company, developments, accounts and all business figures are fictional and were generated from scratch. The methodology and the code are mine; the numbers are simulated.

An interactive budget-planning dashboard (Python, Streamlit, Pandas, Plotly, SQLite) that replaces a spreadsheet-based process. It consolidates the annual budget, tracks **budget vs. actual**, projects **cash flow**, and runs **what-if scenarios** instantly.

![Preview](preview.png)

## The problem

The annual budget lived in spreadsheets. Consolidating it, comparing it with actuals, and answering questions such as *"what happens to cash if construction slips by three months?"* meant manual rework every time.

## What it does

- **Budget view**: period selector (cumulative or single month), KPI summary (gross/net revenue, EBITDA, EBITDA margin, net income, projected closing balance), monthly revenue vs. expenses, top revenues and expenses, and a consolidated cash projection.
- **Budget vs. Actual**: filters by department and account group, favorable/unfavorable balance per account, and CSV export.
- **Scenario simulator** (sidebar), combinable:
  - *Construction delay*: shifts a development's contractor spending by 1-6 months (installments pushed past December are dropped).
  - *Sales curve*: varies a development's lot-sale revenue by -50% to +50%.
  - The impact propagates to revenue, EBITDA, net income, and the cash projection, always shown next to the original values.

## Architecture

```mermaid
flowchart LR
    A[Source data] --> B[ETL / validation]
    B --> C[(SQLite)]
    C --> D[Streamlit dashboard]
    D --> E[Scenario simulator]
```

In the original (private) project, the source was the company's budget workbook. This public version replaces that step with a **synthetic data generator** that emits the same schema, so everything downstream is unchanged.

- `synthetic_data.py`: generates a fictional budget with a fixed seed (reproducible) and derives the consolidated indicators (gross/net revenue, contribution margin, EBITDA, net income, cash balance) from the account-level detail.
- `storage.py`: idempotent SQLite sync. It hashes the content (SHA-256) and only rewrites the database when the data changed, inside a transaction with rollback on error.
- `app.py`: the dashboard and the scenario logic.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Requires Python 3.11+. No input files are needed; the data is generated on startup.

## About the synthetic data

Distributions (sales ramps, seasonality, noise) were defined by hand and are **not** calibrated on any real company data. "Actuals" exist only up to October, to show the budget-vs-actual tracking. Changing `SEMENTE` in `synthetic_data.py` produces a different, equally fictional dataset.

## Notes

- The interface is currently in Portuguese.
- Chart-of-accounts codes (e.g. `1.01.01.04`, `2.01.01.05`) follow a generic hierarchical structure and are used by the scenario logic.

## Stack

Python · Streamlit · Pandas · NumPy · Plotly · SQLite
