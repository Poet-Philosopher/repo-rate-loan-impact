"""Loading and validating the (illustrative) bank data file."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import config as cfg

REQUIRED_BANK_KEYS = ("name", "spreads", "processing_fee_pct", "processing_fee_cap_inr")


class BankDataError(ValueError):
    """Raised when data/banks.json is missing or malformed."""


def load_banks(path: Path | str = cfg.BANKS_FILE) -> dict[str, Any]:
    """Load and validate the bank data file.

    Returns a dict with ``banks`` (list of bank dicts), ``disclaimer`` and
    ``last_updated``.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            raw = json.load(handle)
    except FileNotFoundError as exc:
        raise BankDataError(f"Bank data file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise BankDataError(f"Bank data file is not valid JSON: {exc}") from exc

    banks = raw.get("banks")
    if not isinstance(banks, list) or not banks:
        raise BankDataError("banks.json must contain a non-empty 'banks' list.")

    for bank in banks:
        missing = [key for key in REQUIRED_BANK_KEYS if key not in bank]
        if missing:
            raise BankDataError(f"Bank entry is missing keys {missing}: {bank}")
        for loan_type in cfg.LOAN_TYPES:
            for table in ("spreads", "processing_fee_pct"):
                if loan_type not in bank[table]:
                    raise BankDataError(
                        f"Bank '{bank['name']}' has no '{loan_type}' entry in '{table}'."
                    )
    return {
        "banks": banks,
        "disclaimer": raw.get("_disclaimer", ""),
        "last_updated": raw.get("last_updated", ""),
    }


def get_bank(banks: list[dict[str, Any]], name: str) -> dict[str, Any]:
    """Return the bank dict called ``name``."""
    for bank in banks:
        if bank["name"] == name:
            return bank
    raise BankDataError(f"Unknown bank: {name}")
