"""Pure loan maths: EMI, amortization, repo-rate scenarios, bank comparison.

No Streamlit imports here, so everything is unit-testable. Values are rounded
only for display (in the UI layer), never inside calculations.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pandas as pd

from . import config as cfg

MONTHLY_COLUMNS = [
    "Month",
    "Year",
    "Opening Balance",
    "Interest Paid",
    "Principal Paid",
    "Total Paid",
    "Closing Balance",
]
YEARLY_COLUMNS = [
    "Year",
    "Opening Balance",
    "Principal Paid",
    "Interest Paid",
    "Total Paid",
    "Closing Balance",
    "% of Loan Paid",
]


class LoanInputError(ValueError):
    """Raised for invalid loan inputs. Messages are written for end users."""


# --------------------------------------------------------------------------- #
# Basic helpers and validation
# --------------------------------------------------------------------------- #
def monthly_rate(annual_rate_pct: float) -> float:
    """Convert an annual percentage rate to a monthly decimal rate."""
    return annual_rate_pct / cfg.MONTHS_PER_YEAR / cfg.PERCENT


def years_to_months(years: float) -> int:
    """Convert a (possibly fractional) tenure in years to whole months."""
    months = int(math.floor(years * cfg.MONTHS_PER_YEAR + 0.5))
    if months < 1:
        raise LoanInputError("Tenure must be at least 1 month.")
    return months


def validate_loan_inputs(principal: float, annual_rate_pct: float, months: int) -> None:
    """Raise :class:`LoanInputError` if any loan input is unusable."""
    values = (principal, annual_rate_pct, months)
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in values):
        raise LoanInputError("Please enter valid numbers for the loan details.")
    if principal <= 0:
        raise LoanInputError("Loan amount must be greater than zero.")
    if annual_rate_pct < 0:
        raise LoanInputError("Interest rate cannot be negative.")
    if months < 1:
        raise LoanInputError("Tenure must be at least 1 month.")


# --------------------------------------------------------------------------- #
# EMI and totals
# --------------------------------------------------------------------------- #
def emi(principal: float, annual_rate_pct: float, months: int) -> float:
    """Equated monthly instalment.

    EMI = P * r * (1+r)^n / ((1+r)^n - 1); for a 0% rate EMI = P / n.
    """
    validate_loan_inputs(principal, annual_rate_pct, months)
    r = monthly_rate(annual_rate_pct)
    if r == 0:
        return principal / months
    growth = (1 + r) ** months
    return principal * r * growth / (growth - 1)


def total_payable(principal: float, annual_rate_pct: float, months: int) -> float:
    """Total amount paid over the life of the loan (EMI x months)."""
    return emi(principal, annual_rate_pct, months) * months


def total_interest(principal: float, annual_rate_pct: float, months: int) -> float:
    """Total interest paid over the life of the loan."""
    return max(0.0, total_payable(principal, annual_rate_pct, months) - principal)


# --------------------------------------------------------------------------- #
# Amortization
# --------------------------------------------------------------------------- #
def amortization(
    principal: float,
    annual_rate_pct: float,
    months: int,
    emi_amount: float | None = None,
) -> pd.DataFrame:
    """Month-by-month schedule.

    Each month: interest = balance * r; principal = EMI - interest;
    balance -= principal. The final instalment clears the balance exactly, so
    the closing balance is precisely zero.

    If ``emi_amount`` is given, that fixed instalment is used and ``months`` is
    only an upper bound (the loan ends as soon as the balance is cleared; the
    last instalment may be smaller).
    """
    validate_loan_inputs(principal, annual_rate_pct, months)
    r = monthly_rate(annual_rate_pct)
    fixed_emi_mode = emi_amount is not None
    payment = emi(principal, annual_rate_pct, months) if emi_amount is None else emi_amount
    if payment <= 0:
        raise LoanInputError("EMI must be greater than zero.")
    if fixed_emi_mode and payment <= principal * r:
        raise LoanInputError(
            "This EMI does not even cover the monthly interest, so the loan "
            "would never be repaid. Increase the EMI or lower the rate."
        )

    rows: list[tuple[int, int, float, float, float, float, float]] = []
    balance = principal
    for month in range(1, months + 1):
        interest = balance * r
        is_last = (not fixed_emi_mode and month == months) or (
            balance + interest <= payment + cfg.BALANCE_TOLERANCE
        )
        if is_last:
            principal_paid = balance
            paid = balance + interest
            closing = 0.0
        else:
            principal_paid = payment - interest
            paid = payment
            closing = balance - principal_paid
        year = (month - 1) // cfg.MONTHS_PER_YEAR + 1
        rows.append((month, year, balance, interest, principal_paid, paid, closing))
        if is_last:
            break
        balance = closing
    else:
        raise LoanInputError(
            "At this EMI the loan would take longer than "
            f"{cfg.MAX_SIMULATION_MONTHS // cfg.MONTHS_PER_YEAR} years to repay."
        )
    return pd.DataFrame(rows, columns=MONTHLY_COLUMNS)


def yearly_summary(monthly: pd.DataFrame, principal: float) -> pd.DataFrame:
    """Aggregate a monthly schedule into yearly rows (Year 1 = months 1-12...)."""
    grouped = monthly.groupby("Year", sort=True)
    yearly = pd.DataFrame(
        {
            "Opening Balance": grouped["Opening Balance"].first(),
            "Principal Paid": grouped["Principal Paid"].sum(),
            "Interest Paid": grouped["Interest Paid"].sum(),
            "Total Paid": grouped["Total Paid"].sum(),
            "Closing Balance": grouped["Closing Balance"].last(),
        }
    ).reset_index()
    paid_pct = yearly["Principal Paid"].cumsum() / principal * cfg.PERCENT
    yearly["% of Loan Paid"] = paid_pct.clip(upper=cfg.PERCENT)
    return yearly[YEARLY_COLUMNS]


def append_totals_row(yearly: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of the yearly table with a final 'Total' row."""
    out = yearly.astype({"Year": object})
    nan = float("nan")
    out.loc[len(out)] = [
        "Total",
        nan,
        yearly["Principal Paid"].sum(),
        yearly["Interest Paid"].sum(),
        yearly["Total Paid"].sum(),
        nan,
        nan,
    ]
    return out


# --------------------------------------------------------------------------- #
# Same-EMI tenure
# --------------------------------------------------------------------------- #
def tenure_from_emi(principal: float, annual_rate_pct: float, emi_amount: float) -> float:
    """Months needed to repay ``principal`` with a fixed EMI (may be fractional).

    n = -ln(1 - P*r/EMI) / ln(1+r); for a 0% rate n = P / EMI.
    """
    validate_loan_inputs(principal, annual_rate_pct, 1)
    if emi_amount <= 0:
        raise LoanInputError("EMI must be greater than zero.")
    r = monthly_rate(annual_rate_pct)
    if r == 0:
        return principal / emi_amount
    if emi_amount <= principal * r:
        raise LoanInputError(
            "This EMI does not even cover the monthly interest, so the loan "
            "would never be repaid."
        )
    return -math.log(1 - principal * r / emi_amount) / math.log(1 + r)


# --------------------------------------------------------------------------- #
# CIBIL and rate model (EBLR: repo + bank spread + CIBIL premium)
# --------------------------------------------------------------------------- #
def cibil_band(score: int) -> cfg.CibilBand:
    """Return the CIBIL band for ``score`` (300-900)."""
    if not cfg.CIBIL_MIN <= score <= cfg.CIBIL_MAX:
        raise LoanInputError(
            f"CIBIL score must be between {cfg.CIBIL_MIN} and {cfg.CIBIL_MAX}."
        )
    for band in cfg.CIBIL_BANDS:
        if score >= band.min_score:
            return band
    raise LoanInputError("CIBIL score is outside the configured bands.")  # pragma: no cover


def cibil_premium(score: int) -> float:
    """Risk premium (percentage points) added for the given CIBIL score."""
    return cibil_band(score).premium


def approval_unlikely(score: int) -> bool:
    """True when the score is below the approval threshold."""
    return score < cfg.CIBIL_APPROVAL_THRESHOLD


def applicable_rate(
    repo_rate: float,
    bank_spread: float,
    premium: float,
    rate_type: str = cfg.RATE_FLOATING,
) -> float:
    """Interest rate = repo + bank spread + CIBIL premium (+ fixed markup)."""
    if rate_type not in cfg.RATE_TYPES:
        raise LoanInputError(f"Rate type must be one of {cfg.RATE_TYPES}.")
    rate = repo_rate + bank_spread + premium
    if rate_type == cfg.RATE_FIXED:
        rate += cfg.FIXED_RATE_MARKUP
    return rate


def processing_fee(principal: float, fee_pct: float, fee_cap: float) -> float:
    """Processing fee: a percentage of the loan, capped."""
    return min(principal * fee_pct / cfg.PERCENT, fee_cap)


# --------------------------------------------------------------------------- #
# Snapshots, repo scenarios, sensitivity
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class LoanSnapshot:
    """Headline numbers for a loan at one interest rate."""

    rate: float
    emi: float
    total_interest: float
    total_payable: float


def loan_snapshot(principal: float, annual_rate_pct: float, months: int) -> LoanSnapshot:
    """Build a :class:`LoanSnapshot`."""
    monthly_emi = emi(principal, annual_rate_pct, months)
    payable = monthly_emi * months
    return LoanSnapshot(
        rate=annual_rate_pct,
        emi=monthly_emi,
        total_interest=max(0.0, payable - principal),
        total_payable=payable,
    )


@dataclass(frozen=True)
class RepoScenario:
    """Before/after comparison when the repo rate changes (tenure fixed)."""

    before: LoanSnapshot
    after: LoanSnapshot
    repo_change: float

    @property
    def delta_rate(self) -> float:
        return self.after.rate - self.before.rate

    @property
    def delta_emi(self) -> float:
        return self.after.emi - self.before.emi

    @property
    def delta_interest(self) -> float:
        return self.after.total_interest - self.before.total_interest

    @property
    def delta_payable(self) -> float:
        return self.after.total_payable - self.before.total_payable


def repo_scenario(
    principal: float,
    months: int,
    current_repo: float,
    new_repo: float,
    bank_spread: float,
    premium: float,
    rate_type: str = cfg.RATE_FLOATING,
) -> RepoScenario:
    """Compare the loan at the current and new repo rate.

    Fixed-rate loans do not move with the repo rate, so before == after.
    """
    rate_before = applicable_rate(current_repo, bank_spread, premium, rate_type)
    if rate_type == cfg.RATE_FIXED:
        rate_after = rate_before
    else:
        rate_after = applicable_rate(new_repo, bank_spread, premium, rate_type)
    return RepoScenario(
        before=loan_snapshot(principal, rate_before, months),
        after=loan_snapshot(principal, rate_after, months),
        repo_change=new_repo - current_repo,
    )


@dataclass(frozen=True)
class SameEmiScenario:
    """Keep the EMI constant while the rate changes: the tenure moves instead."""

    emi: float
    months_before: int
    months_after: int
    interest_before: float
    interest_after: float
    rate_before: float
    rate_after: float
    principal: float

    @property
    def delta_months(self) -> int:
        return self.months_after - self.months_before

    @property
    def delta_interest(self) -> float:
        return self.interest_after - self.interest_before

    @property
    def payable_before(self) -> float:
        return self.principal + self.interest_before

    @property
    def payable_after(self) -> float:
        return self.principal + self.interest_after

    @property
    def delta_payable(self) -> float:
        return self.payable_after - self.payable_before


def same_emi_scenario(
    principal: float, months: int, rate_before: float, rate_after: float
) -> SameEmiScenario:
    """Tenure and interest if the EMI stays at today's level after a rate change."""
    monthly_emi = emi(principal, rate_before, months)
    schedule = amortization(
        principal, rate_after, cfg.MAX_SIMULATION_MONTHS, emi_amount=monthly_emi
    )
    return SameEmiScenario(
        emi=monthly_emi,
        months_before=months,
        months_after=len(schedule),
        interest_before=total_interest(principal, rate_before, months),
        interest_after=float(schedule["Interest Paid"].sum()),
        rate_before=rate_before,
        rate_after=rate_after,
        principal=principal,
    )


def repo_grid() -> list[float]:
    """The repo-rate values used for the sensitivity curve (3.00% .. 9.00%)."""
    steps = round((cfg.REPO_SCENARIO_MAX - cfg.REPO_SCENARIO_MIN) / cfg.REPO_SCENARIO_STEP)
    return [
        round(cfg.REPO_SCENARIO_MIN + i * cfg.REPO_SCENARIO_STEP, 2) for i in range(steps + 1)
    ]


def repo_point(
    principal: float,
    months: int,
    repo_rate: float,
    bank_spread: float,
    premium: float,
    rate_type: str = cfg.RATE_FLOATING,
) -> dict[str, float]:
    """EMI and total interest at one repo rate."""
    rate = applicable_rate(repo_rate, bank_spread, premium, rate_type)
    snap = loan_snapshot(principal, rate, months)
    return {
        "Repo Rate": repo_rate,
        "Interest Rate": rate,
        "EMI": snap.emi,
        "Total Interest": snap.total_interest,
    }


def sensitivity_curve(
    principal: float,
    months: int,
    bank_spread: float,
    premium: float,
    rate_type: str = cfg.RATE_FLOATING,
) -> pd.DataFrame:
    """EMI and total interest across the repo-rate grid."""
    rows = [
        repo_point(principal, months, repo, bank_spread, premium, rate_type)
        for repo in repo_grid()
    ]
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- #
# Bank comparison
# --------------------------------------------------------------------------- #
def compare_banks(
    banks: list[dict[str, Any]],
    loan_type: str,
    principal: float,
    months: int,
    repo_rate: float,
    premium: float,
    rate_type: str = cfg.RATE_FLOATING,
) -> pd.DataFrame:
    """Same inputs across all banks, sorted by lowest total interest."""
    rows = []
    for bank in banks:
        rate = applicable_rate(repo_rate, bank["spreads"][loan_type], premium, rate_type)
        snap = loan_snapshot(principal, rate, months)
        fee = processing_fee(
            principal, bank["processing_fee_pct"][loan_type], bank["processing_fee_cap_inr"]
        )
        rows.append(
            {
                "Bank": bank["name"],
                "Interest Rate": rate,
                "EMI": snap.emi,
                "Total Interest": snap.total_interest,
                "Total Payable": snap.total_payable,
                "Processing Fee": fee,
            }
        )
    frame = pd.DataFrame(rows).sort_values("Total Interest", kind="stable")
    return frame.reset_index(drop=True)
