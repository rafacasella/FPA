# Revenue Schedule & New-Launch Planning

> **Demo with synthetic data.** Developments, lots and values are fictional and were generated from scratch. The methodology and the code are mine; the business numbers are simulated.

A decision-support app (Python, Streamlit, Pandas, Plotly, SQLite) that builds the consolidated **monthly and annual receipts schedule** of a real-estate portfolio from 2026 to 2050, and helps answer a management question: **when do we need to launch new developments to avoid long periods without receipts?**

![Preview](preview.png)

## The problem

Receipts from developments that are already signed taper off over time. Leadership needs to see, month by month and year by year, where the cash gaps will be, and test how launching new developments in different years would fill them.

## What it does

- **Projects monthly receipts** per development and consolidates them (2026-2050), by month, by year, or for any selectable range.
- **Signed developments and simulated launches** share the same form: pick lots, set the launch date and the timeline parameters; edit or delete at any time. A lot cannot be linked to more than one development.
- **Gap detection:** set the maximum acceptable number of months without receipts; the consolidated schedule flags the intervals that exceed it.
- **Annual target:** choose a yearly receipts goal (R$ 1-30 million) and count how many years in the selected range fall below it; those bars are outlined in the chart.
- **Executive view:** stacked annual chart (signed vs. new launches), monthly detail for the selected range, per-development monthly table and a yearly summary table.

## Receipt rules

1. Construction starts at *launch date + months to start* (default 6).
2. **30% of the value** is received during construction, tied to the sales curve; the **70% balance** is received in a single payment at the end of construction plus a configurable lag (default 6 months).
3. The sales curve is linear and starts at launch: 10% of the total per month for 10 months (configurable). Each monthly sales cohort pays its 30% in equal installments from the later of *sale month* and *construction start* until the last month of construction. Sales made before construction starts therefore begin paying only when the works begin.
4. All amounts are computed **in cents**, so totals are preserved exactly.
5. Receipts outside the 2026-2050 horizon are not shown.

## Project structure

| File | Purpose |
|---|---|
| `modelo.py` | Receipts projection, validation, SQLite persistence, gap detection |
| `demo_data.py` | Synthetic lots, signed developments and sample simulations |
| `app.py` | Streamlit interface |
| `tests/` | Unit tests |

The tests check, among other things, that every projection **conserves the total value** of its lots, that the 30%/70% split holds for different percentages, that lots cannot be reused across developments, and that the synthetic data is reproducible.

## About the synthetic data and the demo

- Lots, names and values were defined by hand (fixed seed) and are not calibrated on any real company data.
- **Each visitor gets an isolated copy of the data**: edits, additions and deletions only affect your session. The sidebar button restores the original demo data.
- In the original (private) project, the same schema is stored in versioned SQLite databases; legacy features that no longer take part in the calculations were left out of this public version.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Run the tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Requires Python 3.11+. No input files are needed.

## Notes

- The interface is currently in Portuguese.

## Stack

Python · Streamlit · Pandas · NumPy · Plotly · SQLite
