"""Unit tests for core.calculator."""
import math

import pytest

from core import calculator as calc
from core import config as cfg

PARAMS = [
    (1_000_000, 10.0, 240),
    (2_000_000, 8.5, 240),
    (500_000, 12.0, 30),      # tenure not a whole number of years
    (750_000, 7.25, 7),
    (100_000_000, 9.0, 360),
    (120_000, 0.0, 12),
]


def test_emi_known_value_twenty_year_loan():
    assert calc.emi(1_000_000, 10, 240) == pytest.approx(9650.22, abs=0.01)


def test_emi_known_value_one_year_loan():
    assert calc.emi(100_000, 12, 12) == pytest.approx(8884.88, abs=0.01)


def test_zero_rate_emi_is_principal_over_months():
    assert calc.emi(120_000, 0, 12) == pytest.approx(10_000)
    assert calc.total_interest(120_000, 0, 12) == 0


def test_zero_rate_schedule_has_no_interest_and_clears():
    sched = calc.amortization(120_000, 0, 12)
    assert sched["Interest Paid"].sum() == 0
    assert sched["Closing Balance"].iloc[-1] == 0
    assert len(sched) == 12


@pytest.mark.parametrize("principal,rate,months", PARAMS)
def test_final_balance_is_exactly_zero(principal, rate, months):
    sched = calc.amortization(principal, rate, months)
    assert sched["Closing Balance"].iloc[-1] == 0.0
    assert len(sched) == months


@pytest.mark.parametrize("principal,rate,months", PARAMS)
def test_principal_paid_sums_to_loan(principal, rate, months):
    sched = calc.amortization(principal, rate, months)
    assert sched["Principal Paid"].sum() == pytest.approx(principal, rel=1e-9)


@pytest.mark.parametrize("principal,rate,months", PARAMS)
def test_schedule_interest_matches_closed_form(principal, rate, months):
    sched = calc.amortization(principal, rate, months)
    assert sched["Interest Paid"].sum() == pytest.approx(
        calc.total_interest(principal, rate, months), rel=1e-6, abs=1e-3
    )


@pytest.mark.parametrize("principal,rate,months", PARAMS)
def test_yearly_totals_equal_monthly_totals(principal, rate, months):
    monthly = calc.amortization(principal, rate, months)
    yearly = calc.yearly_summary(monthly, principal)
    for col in ("Principal Paid", "Interest Paid", "Total Paid"):
        assert yearly[col].sum() == pytest.approx(monthly[col].sum(), rel=1e-12)
    assert yearly["Closing Balance"].iloc[-1] == 0.0
    assert yearly["% of Loan Paid"].iloc[-1] == pytest.approx(100.0)
    assert yearly["Opening Balance"].iloc[0] == pytest.approx(principal)


def test_partial_final_year():
    monthly = calc.amortization(500_000, 12.0, 30)
    yearly = calc.yearly_summary(monthly, 500_000)
    assert list(yearly["Year"]) == [1, 2, 3]
    assert (monthly["Year"] == 3).sum() == 6


def test_totals_row():
    monthly = calc.amortization(1_000_000, 9.0, 60)
    yearly = calc.yearly_summary(monthly, 1_000_000)
    with_total = calc.append_totals_row(yearly)
    assert with_total["Year"].iloc[-1] == "Total"
    assert with_total["Principal Paid"].iloc[-1] == pytest.approx(1_000_000)
    assert with_total["Interest Paid"].iloc[-1] == pytest.approx(monthly["Interest Paid"].sum())
    assert len(with_total) == len(yearly) + 1


def test_years_to_months_rounds_fractional_years():
    assert calc.years_to_months(2.5) == 30
    assert calc.years_to_months(0.25) == 3


@pytest.mark.parametrize(
    "score,premium",
    [(900, 0.0), (800, 0.0), (799, 0.25), (750, 0.25), (749, 0.75), (700, 0.75),
     (699, 1.5), (650, 1.5), (649, 2.5), (600, 2.5), (599, 4.0), (300, 4.0)],
)
def test_cibil_bands(score, premium):
    assert calc.cibil_premium(score) == premium


def test_approval_flag():
    assert calc.approval_unlikely(599)
    assert not calc.approval_unlikely(600)


@pytest.mark.parametrize("score", [299, 901, -5])
def test_cibil_out_of_range(score):
    with pytest.raises(calc.LoanInputError):
        calc.cibil_premium(score)


def test_floating_and_fixed_rate_formula():
    assert calc.applicable_rate(5.5, 2.25, 0.25) == pytest.approx(8.0)
    assert calc.applicable_rate(5.5, 2.25, 0.25, cfg.RATE_FIXED) == pytest.approx(
        8.0 + cfg.FIXED_RATE_MARKUP
    )


def test_repo_delta_floating():
    sc = calc.repo_scenario(2_000_000, 240, 5.5, 5.75, 2.25, 0.25)
    assert sc.delta_rate == pytest.approx(0.25)
    assert sc.delta_emi > 0
    assert sc.delta_interest > 0
    assert sc.delta_payable == pytest.approx(sc.delta_emi * 240)
    assert sc.repo_change == pytest.approx(0.25)


def test_repo_cut_lowers_cost():
    sc = calc.repo_scenario(2_000_000, 240, 5.5, 5.25, 2.25, 0.25)
    assert sc.delta_emi < 0 and sc.delta_interest < 0


def test_fixed_rate_ignores_repo_change():
    sc = calc.repo_scenario(2_000_000, 240, 5.5, 7.0, 2.25, 0.25, cfg.RATE_FIXED)
    assert sc.delta_emi == 0 and sc.delta_interest == 0


def test_tenure_from_emi_round_trip():
    monthly_emi = calc.emi(2_000_000, 8.5, 240)
    assert calc.tenure_from_emi(2_000_000, 8.5, monthly_emi) == pytest.approx(240)


def test_tenure_from_emi_zero_rate():
    assert calc.tenure_from_emi(120_000, 0, 10_000) == pytest.approx(12)


def test_tenure_from_emi_rejects_insufficient_emi():
    with pytest.raises(calc.LoanInputError):
        calc.tenure_from_emi(1_000_000, 12, 5_000)  # monthly interest is 10,000


def test_same_emi_scenario_rate_rise_lengthens_loan():
    sc = calc.same_emi_scenario(2_000_000, 240, 8.0, 8.25)
    assert sc.months_after > sc.months_before
    assert sc.delta_interest > 0
    assert sc.delta_payable == pytest.approx(sc.delta_interest)


def test_same_emi_scenario_rate_cut_shortens_loan():
    sc = calc.same_emi_scenario(2_000_000, 240, 8.0, 7.5)
    assert sc.months_after < sc.months_before
    assert sc.delta_interest < 0


def test_same_emi_scenario_no_change():
    sc = calc.same_emi_scenario(2_000_000, 240, 8.0, 8.0)
    assert sc.months_after == 240


def test_sensitivity_curve_is_increasing():
    curve = calc.sensitivity_curve(2_000_000, 240, 2.25, 0.25)
    assert curve["Repo Rate"].iloc[0] == cfg.REPO_SCENARIO_MIN
    assert curve["Repo Rate"].iloc[-1] == cfg.REPO_SCENARIO_MAX
    assert len(curve) == 25
    assert curve["EMI"].is_monotonic_increasing
    assert curve["Total Interest"].is_monotonic_increasing


def test_compare_banks_sorted_by_total_interest():
    banks = [
        {"name": "A", "spreads": {"Home": 3.0}, "processing_fee_pct": {"Home": 0.5},
         "processing_fee_cap_inr": 10_000},
        {"name": "B", "spreads": {"Home": 2.0}, "processing_fee_pct": {"Home": 0.5},
         "processing_fee_cap_inr": 10_000},
    ]
    table = calc.compare_banks(banks, "Home", 2_000_000, 240, 5.5, 0.25)
    assert list(table["Bank"]) == ["B", "A"]
    assert table["Processing Fee"].iloc[0] == 10_000  # 0.5% = 10,000, at the cap


@pytest.mark.parametrize(
    "args",
    [(0, 8, 12), (-1, 8, 12), (1000, -1, 12), (1000, 8, 0), (float("nan"), 8, 12)],
)
def test_invalid_inputs_raise_friendly_errors(args):
    with pytest.raises(calc.LoanInputError):
        calc.emi(*args)


def test_emi_formula_matches_manual_calculation():
    p, annual, n = 300_000, 9.0, 36
    r = annual / 12 / 100
    manual = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    assert calc.emi(p, annual, n) == pytest.approx(manual)
    assert not math.isnan(manual)
