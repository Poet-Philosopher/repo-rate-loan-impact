"""Repo Rate & Loan Impact: Streamlit UI (all calculations live in ``core/``)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

import pandas as pd
import streamlit as st

from core import calculator as calc
from core import charts
from core import config as cfg
from core.data import BankDataError, get_bank, load_banks
from core.formatting import (
    format_duration,
    format_inr,
    format_inr_words,
    format_percent,
)
from ui import widgets as ui

st.set_page_config(
    page_title=f"{cfg.APP_TITLE} | EMI, CIBIL & RBI repo rate",
    page_icon=cfg.APP_ICON,
    layout="wide",
    initial_sidebar_state="collapsed",
)
ui.inject_theme()


# --------------------------------------------------------------------------- #
# Cached wrappers (heavy calculations)
# --------------------------------------------------------------------------- #
@st.cache_data(show_spinner=False)
def get_banks() -> dict[str, Any]:
    """Load bank data once."""
    return load_banks()


@st.cache_data(show_spinner=False)
def get_schedule(principal: float, rate: float, months: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly and yearly amortization schedules."""
    monthly = calc.amortization(principal, rate, months)
    return monthly, calc.yearly_summary(monthly, principal)


@st.cache_data(show_spinner=False)
def get_sensitivity(
    principal: float, months: int, spread: float, premium: float, rate_type: str
) -> pd.DataFrame:
    """Sensitivity curve across the repo-rate grid."""
    return calc.sensitivity_curve(principal, months, spread, premium, rate_type)


@st.cache_data(show_spinner=False)
def get_bank_comparison(
    loan_type: str, principal: float, months: int, repo: float, premium: float, rate_type: str
) -> pd.DataFrame:
    """Bank comparison table (numeric)."""
    banks = get_banks()["banks"]
    return calc.compare_banks(banks, loan_type, principal, months, repo, premium, rate_type)


@st.cache_data(show_spinner=False)
def get_same_emi(
    principal: float, months: int, rate_before: float, rate_after: float
) -> calc.SameEmiScenario:
    """Same-EMI scenario (tenure changes)."""
    return calc.same_emi_scenario(principal, months, rate_before, rate_after)


# --------------------------------------------------------------------------- #
# UI helpers
# --------------------------------------------------------------------------- #
def synced_input(
    label: str,
    key: str,
    min_value: float,
    max_value: float,
    default: float,
    step: float,
    number_format: str | None = None,
) -> float:
    """A number input and a slider that stay in sync. Returns the current value."""
    slider_key, number_key = f"{key}__slider", f"{key}__number"
    if number_key not in st.session_state:
        st.session_state[number_key] = default
        st.session_state[slider_key] = default

    def from_slider() -> None:
        st.session_state[number_key] = st.session_state[slider_key]

    def from_number() -> None:
        st.session_state[slider_key] = st.session_state[number_key]

    st.number_input(
        label, min_value=min_value, max_value=max_value, step=step,
        key=number_key, on_change=from_number, format=number_format,
    )
    st.slider(
        label, min_value=min_value, max_value=max_value, step=step,
        key=slider_key, on_change=from_slider, label_visibility="collapsed",
    )
    return st.session_state[number_key]


def amount_caption(value: float) -> str:
    """'₹20,00,000 (20 Lakh)' caption for an amount."""
    words = format_inr_words(value)
    return f"{format_inr(value)} ({words})" if words else format_inr(value)


def delta(change: float, formatter: Callable[[float], str]) -> ui.Delta:
    """Change versus the current loan. Lower is better for every loan-cost metric."""
    if abs(change) < 1e-9:
        return ui.Delta("No change")
    return ui.Delta(formatter(abs(change)), "bad" if change > 0 else "good", "up" if change > 0 else "down")


def schedule_for_display(df: pd.DataFrame, money_cols: list[str], pct_cols: list[str]) -> pd.DataFrame:
    """Convert numbers to Indian-formatted strings for display."""
    out = df.copy().astype(object)
    for col in money_cols:
        out[col] = out[col].map(format_inr)
    for col in pct_cols:
        out[col] = out[col].map(lambda v: "—" if pd.isna(v) else f"{v:.1f}%")
    for col in ("Year", "Month"):
        if col in out.columns:
            out[col] = out[col].map(str)
    return out


def bold_total_row(row: pd.Series) -> list[str]:
    """Styler helper: bold the 'Total' row."""
    return ["font-weight:500;background-color:rgba(24,24,27,.06)"] * len(row) if row.get("Year") == "Total" else [""] * len(row)


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    """CSV export, rounded to paise (rounding only at the output boundary)."""
    return df.round(2).to_csv(index=False).encode("utf-8")


# --------------------------------------------------------------------------- #
# Tab 1
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class LoanContext:
    """Validated inputs from tab 1, reused by tab 2."""

    loan_type: str
    bank: str
    cibil: int
    principal: float
    years: int
    months: int
    repo: float
    rate_type: str
    spread: float
    premium: float
    rate: float


def render_loan_tab(banks: list[dict[str, Any]]) -> LoanContext | None:
    """Tab 1: loan interest by CIBIL score and bank."""
    bank_names = [b["name"] for b in banks]
    with st.container(border=True, key="panel-loan"):
        c1, c2, c3 = st.columns(3)
        loan_type = c1.selectbox("Loan type", cfg.LOAN_TYPES, index=cfg.LOAN_TYPES.index(cfg.DEFAULT_LOAN_TYPE))
        bank_name = c2.selectbox("Bank", bank_names, index=bank_names.index(cfg.DEFAULT_BANK))
        rate_type = c3.radio(
            "Rate type", cfg.RATE_TYPES, horizontal=True,
            format_func=lambda v: "Floating (linked to repo)" if v == cfg.RATE_FLOATING else "Fixed",
        )
        c4, c5 = st.columns(2)
        with c4:
            cibil = int(synced_input("CIBIL score", "cibil", cfg.CIBIL_MIN, cfg.CIBIL_MAX,
                                     cfg.DEFAULT_CIBIL, 1, "%d"))
        with c5:
            principal = int(synced_input("Loan amount (₹)", "loan_amount", cfg.LOAN_MIN, cfg.LOAN_MAX,
                                         cfg.DEFAULT_LOAN_AMOUNT, cfg.LOAN_STEP, "%d"))
            st.caption(amount_caption(principal))
        c6, c7 = st.columns(2)
        with c6:
            years = int(synced_input("Tenure (years)", "tenure", cfg.TENURE_MIN_YEARS, cfg.TENURE_MAX_YEARS,
                                     cfg.DEFAULT_TENURE_YEARS, 1, "%d"))
        repo = c7.number_input(
            "Current RBI repo rate (%)", min_value=cfg.REPO_INPUT_MIN, max_value=cfg.REPO_INPUT_MAX,
            value=cfg.DEFAULT_REPO_RATE, step=cfg.REPO_INPUT_STEP, format="%.2f", key="repo_current",
            help="Editable. Update this if the RBI changes the repo rate.",
        )

    max_years = cfg.MAX_TENURE_YEARS[loan_type]
    if years > max_years:
        st.error(f"{loan_type} loans usually run up to {max_years} years. Please reduce the tenure to {max_years} years or less.")
        return None

    try:
        band = calc.cibil_band(cibil)
        spread = get_bank(banks, bank_name)["spreads"][loan_type]
        rate = calc.applicable_rate(repo, spread, band.premium, rate_type)
        months = years * cfg.MONTHS_PER_YEAR
        snap = calc.loan_snapshot(principal, rate, months)
    except (calc.LoanInputError, BankDataError) as exc:
        st.error(str(exc))
        return None

    if calc.approval_unlikely(cibil):
        st.warning(
            f"A CIBIL score below {cfg.CIBIL_APPROVAL_THRESHOLD} makes loan approval unlikely. "
            "The numbers below show what the loan would cost *if* approved."
        )

    ui.render_cards([
        ui.percent_card("Applicable interest rate", rate, sub=f"CIBIL band: {band.label}"),
        ui.inr_card("Monthly EMI", snap.emi, featured=True),
        ui.inr_card("Total interest", snap.total_interest),
        ui.inr_card("Total payable", snap.total_payable),
    ], key="cards-loan")

    left, right = st.columns([5, 7], gap="large")
    with left:
        st.plotly_chart(charts.principal_interest_pie(principal, snap.total_interest), use_container_width=True)
    with right:
        parts = [("RBI repo rate", repo), (f"{bank_name} spread ({loan_type})", spread),
                 (f"CIBIL risk premium ({cibil})", band.premium)]
        if rate_type == cfg.RATE_FIXED:
            parts.append(("Fixed-rate markup", cfg.FIXED_RATE_MARKUP))
        note = ("Fixed-rate loans do not change when the repo rate changes"
                if rate_type == cfg.RATE_FIXED else "Rate = repo + bank spread + CIBIL premium (EBLR model)")
        st.markdown(
            ui.ledger_html("How your rate is built", [(label, format_percent(value)) for label, value in parts],
                           ("Applicable rate", format_percent(rate)), note),
            unsafe_allow_html=True,
        )

    st.subheader("Compare banks")
    st.caption("Same inputs across all banks, sorted by lowest total interest. Sample data, not live rates")
    comparison = get_bank_comparison(loan_type, principal, months, repo, band.premium, rate_type)
    st.markdown(ui.comparison_html(comparison, bank_name), unsafe_allow_html=True)
    best = comparison.iloc[0]
    st.markdown(
        f'<p class="summary">Lowest total interest: <b>{best["Bank"]}</b> at {format_percent(best["Interest Rate"])}, '
        f'with {format_inr(best["Total Interest"])} in interest.</p>',
        unsafe_allow_html=True,
    )

    return LoanContext(loan_type, bank_name, cibil, principal, years, months, repo, rate_type,
                       spread, band.premium, rate)


# --------------------------------------------------------------------------- #
# Tab 2
# --------------------------------------------------------------------------- #
MODE_TENURE_FIXED = "Keep tenure, EMI changes"
MODE_EMI_FIXED = "Keep the same EMI, tenure changes"


def summary_sentence(change: float, emi_delta: float, interest_delta: float) -> str:
    """Plain-English summary for a repo change with fixed tenure."""
    if abs(change) < 1e-9:
        return "Move the new repo rate slider to see how a change would affect your loan."
    rising = change > 0
    direction = "increase" if rising else "decrease"
    verb = "raises" if rising else "lowers"
    return (f"A {abs(change):.2f}% {direction} in the repo rate {verb} your EMI by "
            f"{format_inr(abs(emi_delta))} and total interest by {format_inr(abs(interest_delta))}.")


def round_to_step(value: float, step: float) -> float:
    """Round to the nearest slider step."""
    return round(round(value / step) * step, 2)


def render_repo_tab(ctx: LoanContext | None) -> None:
    """Tab 2: repo rate impact."""
    if ctx is None:
        st.info("Fix the inputs in the first tab to see the repo-rate impact.")
        return

    st.caption(f"Using your Tab 1 loan: {ctx.loan_type} loan at {ctx.bank}, {format_inr(ctx.principal)}, "
               f"{ctx.years} years, CIBIL {ctx.cibil}, current repo {format_percent(ctx.repo)}.")
    if "new_repo" not in st.session_state:
        default = round_to_step(ctx.repo + cfg.REPO_SCENARIO_DEFAULT_SHIFT, cfg.REPO_SCENARIO_STEP)
        st.session_state["new_repo"] = min(max(default, cfg.REPO_SCENARIO_MIN), cfg.REPO_SCENARIO_MAX)
    new_repo = st.slider("New repo rate (%)", cfg.REPO_SCENARIO_MIN, cfg.REPO_SCENARIO_MAX,
                         step=cfg.REPO_SCENARIO_STEP, key="new_repo", format="%.2f")
    mode = st.radio("What stays the same?", (MODE_TENURE_FIXED, MODE_EMI_FIXED), horizontal=True)

    if ctx.rate_type == cfg.RATE_FIXED:
        st.info("You chose a fixed-rate loan, so a repo-rate change does not affect it. "
                "Switch to Floating in Tab 1 to see the impact.")

    try:
        scenario = calc.repo_scenario(ctx.principal, ctx.months, ctx.repo, new_repo,
                                      ctx.spread, ctx.premium, ctx.rate_type)
        change = new_repo - ctx.repo
        if mode == MODE_TENURE_FIXED:
            b, a = scenario.before, scenario.after
            ui.render_cards([
                ui.percent_card("Interest rate", a.rate, sub=f"Before: {format_percent(b.rate)}",
                                delta=delta(scenario.delta_rate, lambda v: f"{v:.2f}%")),
                ui.inr_card("Monthly EMI", a.emi, sub=f"Before: {format_inr(b.emi)}",
                            delta=delta(scenario.delta_emi, format_inr), featured=True),
                ui.inr_card("Total interest", a.total_interest, sub=f"Before: {format_inr(b.total_interest)}",
                            delta=delta(scenario.delta_interest, format_inr)),
                ui.inr_card("Total payable", a.total_payable, sub=f"Before: {format_inr(b.total_payable)}",
                            delta=delta(scenario.delta_payable, format_inr)),
            ], key="cards-repo")
            st.markdown(f'<p class="summary">{summary_sentence(change, scenario.delta_emi, scenario.delta_interest)}</p>',
                        unsafe_allow_html=True)
        else:
            same = get_same_emi(ctx.principal, ctx.months, scenario.before.rate, scenario.after.rate)
            tenure_delta = ui.Delta("No change") if same.delta_months == 0 else ui.Delta(
                format_duration(abs(same.delta_months)),
                "bad" if same.delta_months > 0 else "good",
                "up" if same.delta_months > 0 else "down")
            ui.render_cards([
                ui.text_card("New tenure", format_duration(same.months_after),
                             sub=f"Before: {format_duration(same.months_before)}", delta=tenure_delta),
                ui.inr_card("Monthly EMI (unchanged)", same.emi, featured=True),
                ui.inr_card("Total interest", same.interest_after, sub=f"Before: {format_inr(same.interest_before)}",
                            delta=delta(same.delta_interest, format_inr)),
                ui.inr_card("Total payable", same.payable_after, sub=f"Before: {format_inr(same.payable_before)}",
                            delta=delta(same.delta_payable, format_inr)),
            ], key="cards-repo")
            if same.delta_months == 0:
                sentence = "Move the new repo rate slider to see how your tenure would change."
            else:
                longer = same.delta_months > 0
                sentence = (
                    f"If you keep paying {format_inr(same.emi)} a month, a {abs(change):.2f}% "
                    f"{'increase' if change > 0 else 'decrease'} in the repo rate makes your loan "
                    f"{format_duration(abs(same.delta_months))} {'longer' if longer else 'shorter'} "
                    f"and {'adds' if same.delta_interest > 0 else 'saves'} "
                    f"{format_inr(abs(same.delta_interest))} in interest.")
            st.markdown(f'<p class="summary">{sentence}</p>', unsafe_allow_html=True)

        curve = get_sensitivity(ctx.principal, ctx.months, ctx.spread, ctx.premium, ctx.rate_type)
        current_pt = calc.repo_point(ctx.principal, ctx.months, ctx.repo, ctx.spread, ctx.premium, ctx.rate_type)
        new_pt = calc.repo_point(ctx.principal, ctx.months, new_repo, ctx.spread, ctx.premium, ctx.rate_type)
        st.plotly_chart(charts.sensitivity_chart(curve, current_pt, new_pt), use_container_width=True)
        if not cfg.REPO_SCENARIO_MIN <= ctx.repo <= cfg.REPO_SCENARIO_MAX:
            st.caption("Your current repo rate is outside the 3%-9% curve, so its marker sits at the edge of the chart.")
    except calc.LoanInputError as exc:
        st.error(str(exc))


# --------------------------------------------------------------------------- #
# Tab 3
# --------------------------------------------------------------------------- #
def render_emi_tab() -> None:
    """Tab 3: standalone EMI calculator with amortization."""
    with st.container(border=True, key="panel-emi"):
        c1, c2, c3 = st.columns(3)
        with c1:
            principal = int(synced_input("Principal amount (₹)", "emi_principal", cfg.LOAN_MIN,
                                         cfg.EMI_PRINCIPAL_MAX, cfg.EMI_DEFAULT_PRINCIPAL, cfg.LOAN_STEP, "%d"))
            st.caption(amount_caption(principal))
        with c2:
            rate = float(synced_input("Annual interest rate (%)", "emi_rate", cfg.EMI_RATE_MIN,
                                      cfg.EMI_RATE_MAX, cfg.EMI_DEFAULT_RATE, cfg.EMI_RATE_STEP, "%.2f"))
        with c3:
            unit = st.radio("Tenure unit", ("Years", "Months"), horizontal=True, key="emi_unit")
            if unit == "Years":
                tenure_years = float(synced_input("Loan tenure (years)", "emi_years", cfg.EMI_TENURE_YEARS_MIN,
                                                  cfg.EMI_TENURE_YEARS_MAX, cfg.EMI_DEFAULT_TENURE_YEARS,
                                                  cfg.EMI_TENURE_YEARS_STEP, "%.2f"))
                months = calc.years_to_months(tenure_years)
            else:
                months = int(synced_input("Loan tenure (months)", "emi_months", cfg.EMI_TENURE_MONTHS_MIN,
                                          cfg.EMI_TENURE_MONTHS_MAX, cfg.EMI_DEFAULT_TENURE_MONTHS, 1, "%d"))
            st.caption(f"= {format_duration(months)} ({months} monthly instalments)")

    try:
        monthly, yearly = get_schedule(float(principal), rate, months)
        snap = calc.loan_snapshot(principal, rate, months)
    except calc.LoanInputError as exc:
        st.error(str(exc))
        return

    ratio = snap.total_interest / principal
    ui.render_cards([
        ui.inr_card("Monthly EMI", snap.emi, featured=True),
        ui.inr_card("Total interest", snap.total_interest),
        ui.inr_card("Total payment", snap.total_payable),
        ui.Card("Interest to principal", f"{ratio:.2f}x", value=round(ratio, 2), suffix="x", decimals=2,
                sub=f"Interest is {ratio * cfg.PERCENT:.0f}% of principal"),
    ], key="cards-emi")
    if rate == 0:
        st.caption("0% interest: EMI = principal ÷ months")
    if months % cfg.MONTHS_PER_YEAR:
        st.caption(f"The final year covers only {months % cfg.MONTHS_PER_YEAR} month(s), because the tenure is not a whole number of years.")

    view = st.radio("Amortization view", ("Yearly", "Monthly"), horizontal=True, key="emi_view")
    money = ["Opening Balance", "Principal Paid", "Interest Paid", "Total Paid", "Closing Balance"]
    if view == "Yearly":
        with_totals = calc.append_totals_row(yearly)
        shown = schedule_for_display(with_totals, money, ["% of Loan Paid"])
        st.dataframe(shown.style.apply(bold_total_row, axis=1), hide_index=True, use_container_width=True)
    else:
        years_available = sorted(monthly["Year"].unique())
        choice = st.selectbox("Show year", ["All years"] + [f"Year {y}" for y in years_available])
        subset = monthly if choice == "All years" else monthly[monthly["Year"] == int(choice.split()[1])]
        shown = schedule_for_display(
            subset, ["Opening Balance", "Interest Paid", "Principal Paid", "Total Paid", "Closing Balance"], [])
        st.dataframe(shown, hide_index=True, use_container_width=True, height=400)

    d1, d2 = st.columns(2)
    d1.download_button("Download yearly schedule (CSV)", to_csv_bytes(calc.append_totals_row(yearly)),
                       "yearly_amortization.csv", "text/csv", use_container_width=True)
    d2.download_button("Download monthly schedule (CSV)", to_csv_bytes(monthly),
                       "monthly_amortization.csv", "text/csv", use_container_width=True)

    st.plotly_chart(charts.yearly_stacked_bar(yearly), use_container_width=True)
    st.plotly_chart(charts.balance_line(monthly, principal), use_container_width=True)


# --------------------------------------------------------------------------- #
# Page
# --------------------------------------------------------------------------- #
def render_footer() -> None:
    """How-it-works expander, disclaimer and credit line."""
    with st.expander("How it works"):
        st.markdown(
            "- **Floating rate** = RBI repo rate + bank spread + CIBIL risk premium (EBLR model)\n"
            "- **EMI** = P × r × (1+r)ⁿ ÷ ((1+r)ⁿ − 1), where r = annual rate ÷ 12 ÷ 100 and n = months\n"
            "- **Each month**: interest = balance × r; principal = EMI − interest; balance −= principal\n"
            "- **Same-EMI tenure**: n = −ln(1 − P·r ÷ EMI) ÷ ln(1 + r)\n"
            "- **CIBIL premium bands**: 800+ → 0%, 750-799 → 0.25%, 700-749 → 0.75%, 650-699 → 1.5%, "
            "600-649 → 2.5%, below 600 → 4% (approval unlikely)\n"
            "- Numbers are rounded only for display, never inside the calculations"
        )
    st.markdown(
        '<div class="fineprint">Estimates only, not financial advice. Bank spreads and fees are illustrative '
        "sample data, not live bank rates. Check with your bank before making decisions."
        f'<div class="credit">Built by {cfg.AUTHOR_NAME} · '
        f'<a href="{cfg.GITHUB_URL}" target="_blank" rel="noreferrer">GitHub</a> · '
        f'<a href="{cfg.LINKEDIN_URL}" target="_blank" rel="noreferrer">LinkedIn</a> · '
        f'<a href="{cfg.REPO_URL}" target="_blank" rel="noreferrer">Source code</a></div></div>',
        unsafe_allow_html=True,
    )


def updated_label(raw: str) -> str:
    """'2026-10-10' -> '10 Oct 2026' (empty if the date is missing or malformed)."""
    try:
        return datetime.strptime(raw, "%Y-%m-%d").strftime("%d %b %Y").lstrip("0")
    except ValueError:
        return ""


def main() -> None:
    """Render the app."""
    try:
        data = get_banks()
    except BankDataError as exc:
        st.error(f"Could not load bank data: {exc}")
        st.stop()

    stamp = updated_label(data.get("last_updated", ""))
    ui.render_header(
        cfg.APP_HEADLINE,
        cfg.APP_TAGLINE,
        "Illustrative bank data" + (f" · updated {stamp}" if stamp else ""),
        [("GitHub", cfg.GITHUB_URL), ("LinkedIn", cfg.LINKEDIN_URL), ("Source code", cfg.REPO_URL)],
    )

    tab1, tab2, tab3 = st.tabs(["Loan Interest by CIBIL & Bank", "Repo Rate Impact", "EMI Calculator"])
    with tab1:
        ctx = render_loan_tab(data["banks"])
    with tab2:
        render_repo_tab(ctx)
    with tab3:
        render_emi_tab()
    render_footer()


main()
