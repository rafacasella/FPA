# Launch Sales Curve & Feasibility Simulator

> **Demo with synthetic data.** Developments, lot counts, prices and costs are fictional and were created from scratch. The methodology and the code are mine; the business numbers are simulated.

An interactive simulator for evaluating the launch of a land-development project (Python, Streamlit, Pandas, Plotly). It projects the **sales curve** of a new launch from the history of previous ones, builds the **cash flow over the full contract life (up to 167 months)**, and computes **NPV, IRR and payback** with a sensitivity grid.

![Preview](preview.png)

## The problem

Evaluating a launch means testing, together, the sales pace, the payment mix (cash vs. installments), the discount policy and the lot price, and then seeing how all of that plays out in cash and in returns, including installments that run for up to 160 months.

## What it does

**Sales curve tab**
- Learns the conversion rate and the period-by-period sales distribution from historical launches, and applies them to the new launch.
- Scenario controls: demand adjustment (-50% to +50%), payment profile (cash / 10% down + 35 installments / 10% down + 160 installments), cash discount, and average lot price.
- Compares the projection with historical launches and with a reference curve.
- Splits lots and receipts between the total project and the developer's share.

**Feasibility tab**
- Monthly cash flow over a selectable horizon (7 to 167 months): receipts, land, infrastructure, commissions, marketing, taxes and overhead.
- **NPV, IRR (annualized), simple and discounted payback, maximum cash exposure**, contracted sales value (VGV), nominal result and margin.
- **Sensitivity grid:** NPV as a function of lot price x discount rate.
- Annual cash-flow summary and CSV export.

## Modeling assumptions

- **All inventory sells within 7 periods.** The demand adjustment changes the *pace* of sales (how much is sold in each period), not the total volume.
- Down payment (10%) is received in the month of the sale; the balance is split into equal monthly installments starting the following month.
- The **last possible receipt is at month 166** (sale in the 7th period + 160 installments), so the full horizon is 167 months. A shorter horizon, such as 160, leaves out the final installments of the latest sales; the app warns about it.
- Cost conventions: land is paid at month 0; infrastructure is spread evenly over the construction period; commission and marketing are a percentage of the contracted value in the month of the sale; taxes are a percentage of receipts.
- Feasibility is computed for the **whole project (100% of lots)**.

## Project structure

| File | Purpose |
|---|---|
| `model.py` | Sales projection, payment profiles, receipts schedule, input validation |
| `finance.py` | Cash-flow builder, NPV, IRR (bisection), payback |
| `synthetic_data.py` | Fictional launch history |
| `app.py` | Streamlit interface |
| `tests/` | Unit tests |

The tests check, among other things, that with the full horizon **total receipts equal lots x price** (no installment is lost or double-counted), that NPV is zero at the IRR, and that the inventory always sells out within 7 periods.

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
- All cost premises are editable in the sidebar and are fictional.

## Stack

Python · Streamlit · Pandas · NumPy · Plotly
