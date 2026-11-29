# Repo Rate & Loan Impact

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://repo-rate-loan-impact-jsfebchzqxbfmnduqedckk.streamlit.app)

**Live demo:** https://repo-rate-loan-impact-jsfebchzqxbfmnduqedckk.streamlit.app

A Streamlit web app that shows how your **CIBIL score**, your **bank** and the **RBI repo rate** change your loan's interest rate, EMI and total interest, plus a standalone **EMI calculator** with a full amortization schedule.

![Demo animation](assets/repo-rate-impact-demo.gif)

*The animation above is an illustration made with the app's own calculator (₹20,00,000 home loan, 20 years, CIBIL 750).*

## Features

| Tab | What it does |
| --- | --- |
| **Loan Interest by CIBIL & Bank** | Estimates your rate, EMI, total interest and total payable; compares 7 banks (best one highlighted); principal vs interest donut chart. |
| **Repo Rate Impact** | Move the repo rate (3.00% to 9.00%) and see before/after rate, EMI, interest and payable with green/red deltas. "Keep the same EMI" mode shows how the tenure changes. Sensitivity curve with current/new markers and a plain-English summary. |
| **EMI Calculator** | Independent calculator (amount, rate, tenure in years or months). Yearly or monthly amortization, totals row, stacked bar and balance charts, CSV downloads. Handles 0% interest and non-whole-year tenures. |

> **Disclaimer:** Estimates only, not financial advice. Bank spreads and fees in `data/banks.json` are **illustrative sample data, not live bank rates**.

## Formulas

- Monthly rate `r = annual rate / 12 / 100`, `n` = tenure in months
- `EMI = P * r * (1+r)^n / ((1+r)^n - 1)` (for 0%: `EMI = P / n`)
- Each month: `interest = balance * r`, `principal = EMI - interest`, `balance -= principal`
- Yearly rows aggregate monthly rows (Year 1 = months 1-12, and so on)
- Floating rate (EBLR model) = `repo rate + bank spread + CIBIL premium`
- Same-EMI tenure: `n = -ln(1 - P*r/EMI) / ln(1+r)`
- Values are rounded only for display; the final balance is exactly zero

CIBIL premium bands (edit in `core/config.py`):

| Score | Premium |
| --- | --- |
| 800+ | 0% |
| 750-799 | 0.25% |
| 700-749 | 0.75% |
| 650-699 | 1.5% |
| 600-649 | 2.5% |
| below 600 | 4% (approval unlikely warning) |

## Project structure

```
repo-rate-loan-impact/
  app.py                  UI only (3 tabs)
  ui/widgets.py           Theme loader, React component wrapper, ledger and bank table HTML
  ui/theme.css            Design tokens and Streamlit overrides
  ui/bits/                React + Vite source for the React Bits component (dist/ is committed)
  core/calculator.py      EMI, amortization, yearly aggregation, tenure_from_emi, repo scenarios
  core/config.py          CIBIL bands, defaults, limits, branding/links
  core/charts.py          Plotly chart builders
  core/formatting.py      Indian number formatting (lakh/crore)
  core/data.py            banks.json loader + validation
  data/banks.json         Illustrative bank spreads and fees
  tests/                  pytest suite
  wake_up.py              Playwright script that wakes the sleeping app
  .github/workflows/wake_up.yml
  .streamlit/config.toml  Theme
```

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Use Python 3.12 (the pinned package versions do not support newer releases such as 3.14 yet).

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Deploy on Streamlit Community Cloud

1. Push this repo to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) and sign in with GitHub.
3. Click **Create app** and choose **Deploy a public app from GitHub**.
4. Pick repository `Poet-Philosopher/repo-rate-loan-impact`, branch `main`, main file path `app.py`.
5. Open **Advanced settings** and choose **Python 3.12**. (Community Cloud ignores `runtime.txt`; the Python version is set here when the app is created.)
6. Set a custom subdomain, then click **Deploy**.

## Keep the app awake (wake-up workflow)

Community Cloud puts apps to sleep after a period without visitors, and a plain HTTP ping does not wake them. `wake_up.py` opens the app in headless Chromium and clicks **"Yes, get this app back up!"** if it appears. A GitHub Actions workflow runs it every 8 hours.

1. In your GitHub repo go to **Settings > Secrets and variables > Actions** (not "Agents"), stay on the **Secrets** tab and click **New repository secret**.
2. Name: `STREAMLIT_APP_URL`. Value: your full app URL, for example `https://repo-rate-loan-impact-jsfebchzqxbfmnduqedckk.streamlit.app`.
3. Open the **Actions** tab, choose **Wake up Streamlit app** and click **Run workflow** to test it. A successful run logs `SUCCESS: app is awake and fully loaded`.

Run it locally (optional):

```bash
pip install playwright==1.48.0
playwright install chromium
STREAMLIT_APP_URL="https://your-app.streamlit.app" python wake_up.py
```

### Troubleshooting: the app still sleeps

- **Workflow fails with exit code 2 or "STREAMLIT_APP_URL is not set"**: the secret is missing, misspelled, or was added under the wrong section (Agents or Variables instead of Actions secrets). Add it as a repository secret and re-run.
- **Workflow is green but the app still sleeps**: open the latest run log and check for "SUCCESS". Make sure the secret URL is the exact public app URL.
- **Scheduled runs stopped**: GitHub disables scheduled workflows after about 60 days without repo activity. Push a small commit or re-enable the workflow in the Actions tab.
- **Schedules can be delayed**: GitHub cron is best-effort and may run late at busy times. Change `0 */8 * * *` to `0 */6 * * *` for extra margin.
- **Wake-up button text changed**: if Streamlit changes the button wording, update `WAKE_BUTTON_TEXT` in `wake_up.py`.
- **Timeouts on cold start**: raise `APP_LOAD_TIMEOUT_S` in `wake_up.py`.
- **App crashed rather than slept**: open the app, click **Manage app** and read the logs.

## Update the bank data

Edit `data/banks.json`. Each bank has:

- `spreads`: percentage points added to the repo rate, per loan type (Home, Personal, Car, Education)
- `processing_fee_pct`: fee as a percentage of the loan, per loan type
- `processing_fee_cap_inr`: maximum fee in rupees

To add a bank, copy an existing block, change `name` and the numbers. Restart the app (or push the change to redeploy) to pick it up. Keep the data labelled as illustrative unless you source it from official bank pages.

Other settings (CIBIL bands, defaults, limits, your LinkedIn link, your display name) live in `core/config.py`.

## Interface

The header and metric cards are a small React component ([React Bits](https://reactbits.dev): `BlurText`, `CountUp`, `SpotlightCard`) embedded in Streamlit as a custom component. The built bundle in `ui/bits/dist` is committed, so deploying needs no Node step. Everything else (inputs, tabs, charts) is Streamlit and Plotly styled by `ui/theme.css` and `core/charts.py`. If `dist/` is missing the app falls back to plain HTML cards.

To change the component:

```bash
cd ui/bits
npm install
npm run build      # writes ui/bits/dist, commit it
```

React Bits components are MIT with the Commons Clause (David Haz); copies live in `ui/bits/src/bits/`. `CountUp` was extended with Indian (lakh/crore) digit grouping.

## Tech

Python 3.12, Streamlit, Plotly, pandas, pytest, React 18, Vite, React Bits, Playwright (wake-up only).

## Author

Built by [Poet-Philosopher](https://github.com/Poet-Philosopher) · [LinkedIn](https://www.linkedin.com/in/abhimanyu-patel-118077215)

## Licence

Add a licence of your choice (for example MIT) before sharing widely.
