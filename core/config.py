"""Central configuration: CIBIL bands, defaults, limits and branding.

Every tunable number in the app lives here so nothing is hard-coded elsewhere.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------- #
# Branding / links (edit these before deploying)
# --------------------------------------------------------------------------- #
APP_TITLE = "Repo Rate & Loan Impact"
APP_ICON = str(Path(__file__).resolve().parent.parent / "assets" / "favicon.png")
APP_HEADLINE = "Estimate your loan rate, EMI and total interest"
APP_TAGLINE = (
    "Priced from your CIBIL score, your bank and the RBI repo rate. "
    "Test a repo-rate change, or run any loan through the EMI calculator."
)
AUTHOR_NAME = "Poet-Philosopher"  # replace with your full name if you wish
GITHUB_USERNAME = "Poet-Philosopher"
GITHUB_URL = f"https://github.com/{GITHUB_USERNAME}"
REPO_URL = f"{GITHUB_URL}/repo-rate-loan-impact"
LINKEDIN_URL = "https://www.linkedin.com/in/abhimanyu-patel-118077215"
LINKEDIN_IS_PLACEHOLDER = "YOUR-LINKEDIN-HANDLE" in LINKEDIN_URL

BANKS_FILE = Path(__file__).resolve().parent.parent / "data" / "banks.json"

# --------------------------------------------------------------------------- #
# Maths constants
# --------------------------------------------------------------------------- #
MONTHS_PER_YEAR = 12
PERCENT = 100
BALANCE_TOLERANCE = 1e-6          # rupees; treats smaller residuals as zero
MAX_SIMULATION_MONTHS = 1200      # 100 years safety cap for fixed-EMI simulations
INR_PER_LAKH = 100_000
INR_PER_CRORE = 10_000_000

# --------------------------------------------------------------------------- #
# Loan types, CIBIL, rate model
# --------------------------------------------------------------------------- #
LOAN_TYPES: tuple[str, ...] = ("Home", "Personal", "Car", "Education")
MAX_TENURE_YEARS: dict[str, int] = {
    "Home": 30,
    "Personal": 7,
    "Car": 7,
    "Education": 15,
}

RATE_FLOATING = "Floating"
RATE_FIXED = "Fixed"
RATE_TYPES: tuple[str, ...] = (RATE_FLOATING, RATE_FIXED)
# Fixed-rate loans are priced at a markup over the floating equivalent
# (illustrative; fixed rates do not move when the repo rate moves).
FIXED_RATE_MARKUP = 1.00

CIBIL_MIN = 300
CIBIL_MAX = 900
CIBIL_APPROVAL_THRESHOLD = 600    # below this approval is unlikely


@dataclass(frozen=True)
class CibilBand:
    """A CIBIL score band and the risk premium (in % points) it attracts."""

    min_score: int
    premium: float
    label: str


# Ordered from the highest band to the lowest. Edit freely.
CIBIL_BANDS: tuple[CibilBand, ...] = (
    CibilBand(800, 0.00, "Excellent"),
    CibilBand(750, 0.25, "Very good"),
    CibilBand(700, 0.75, "Good"),
    CibilBand(650, 1.50, "Fair"),
    CibilBand(600, 2.50, "Weak"),
    CibilBand(CIBIL_MIN, 4.00, "Poor"),
)

# --------------------------------------------------------------------------- #
# Defaults and input limits
# --------------------------------------------------------------------------- #
DEFAULT_LOAN_TYPE = "Home"
DEFAULT_BANK = "SBI"
DEFAULT_CIBIL = 750
DEFAULT_LOAN_AMOUNT = 2_000_000       # Rs 20,00,000
DEFAULT_TENURE_YEARS = 20
DEFAULT_REPO_RATE = 5.50

LOAN_MIN = 10_000
LOAN_MAX = 100_000_000                # Rs 10 crore
LOAN_STEP = 10_000
TENURE_MIN_YEARS = 1
TENURE_MAX_YEARS = 30

REPO_INPUT_MIN = 0.50
REPO_INPUT_MAX = 15.00
REPO_INPUT_STEP = 0.05

REPO_SCENARIO_MIN = 3.00
REPO_SCENARIO_MAX = 9.00
REPO_SCENARIO_STEP = 0.25
REPO_SCENARIO_DEFAULT_SHIFT = 0.25    # default "new repo" = current + 0.25

# Standalone EMI calculator defaults
EMI_DEFAULT_PRINCIPAL = 2_000_000
EMI_DEFAULT_RATE = 8.5
EMI_RATE_MIN = 0.5
EMI_RATE_MAX = 30.0
EMI_RATE_STEP = 0.05
EMI_DEFAULT_TENURE_YEARS = 20.0
EMI_TENURE_YEARS_MIN = 0.25
EMI_TENURE_YEARS_MAX = 40.0
EMI_TENURE_YEARS_STEP = 0.25
EMI_DEFAULT_TENURE_MONTHS = 240
EMI_TENURE_MONTHS_MIN = 1
EMI_TENURE_MONTHS_MAX = 480
EMI_PRINCIPAL_MAX = LOAN_MAX
