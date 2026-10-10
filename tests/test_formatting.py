"""Unit tests for core.formatting and core.data."""
import pytest

from core import config as cfg
from core.data import BankDataError, get_bank, load_banks
from core.formatting import (
    format_duration,
    format_indian_number,
    format_inr,
    format_inr_compact,
    format_inr_words,
)


@pytest.mark.parametrize(
    "value,expected",
    [(0, "0"), (999, "999"), (1000, "1,000"), (12345, "12,345"), (123456, "1,23,456"),
     (2_000_000, "20,00,000"), (12_345_678, "1,23,45,678"), (-1_50_000, "-1,50,000")],
)
def test_indian_grouping(value, expected):
    assert format_indian_number(value) == expected


def test_decimals_and_rupee_symbol():
    assert format_indian_number(1234567.891, 2) == "12,34,567.89"
    assert format_inr(2_000_000) == "₹20,00,000"
    assert format_inr(float("nan")) == "—"
    assert format_inr(-5000) == "-₹5,000"


def test_words_and_compact():
    assert format_inr_words(2_000_000) == "20 Lakh"
    assert format_inr_words(15_000_000) == "1.5 Crore"
    assert format_inr_words(50_000) == ""
    assert format_inr_compact(500_000) == "₹5 L"
    assert format_inr_compact(25_000_000) == "₹2.5 Cr"
    assert format_inr_compact(9_000) == "₹9,000"


def test_duration():
    assert format_duration(240) == "20 years"
    assert format_duration(243) == "20 years 3 months"
    assert format_duration(1) == "1 month"


def test_bank_file_loads_and_covers_all_loan_types():
    data = load_banks()
    names = [b["name"] for b in data["banks"]]
    assert names == ["SBI", "HDFC", "ICICI", "Axis", "PNB", "Bank of Baroda", "Kotak"]
    assert "ILLUSTRATIVE" in data["disclaimer"]
    assert get_bank(data["banks"], "SBI")["spreads"]["Home"] > 0
    for bank in data["banks"]:
        assert set(cfg.LOAN_TYPES) <= set(bank["spreads"])


def test_missing_bank_file_gives_friendly_error(tmp_path):
    with pytest.raises(BankDataError):
        load_banks(tmp_path / "nope.json")
