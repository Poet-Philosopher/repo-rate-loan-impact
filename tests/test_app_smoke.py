"""Smoke tests: the Streamlit app renders without exceptions."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def _run() -> AppTest:
    return AppTest.from_file(APP, default_timeout=60).run()


def test_default_screen_renders():
    at = _run()
    assert not at.exception
    assert len(at.tabs) == 3


def test_low_cibil_shows_warning():
    at = _run()
    at.number_input(key="cibil__number").set_value(550).run()
    assert not at.exception
    assert any("approval unlikely" in w.value for w in at.warning)


def test_tenure_too_long_for_car_loan_shows_error():
    at = _run()
    at.selectbox[0].set_value("Car").run()
    assert any("usually run up to" in e.value for e in at.error)


def test_months_unit_and_zero_ish_inputs():
    at = _run()
    at.radio(key="emi_unit").set_value("Months").run()
    assert not at.exception


def test_same_emi_mode():
    at = _run()
    mode = [r for r in at.radio if r.label == "What stays the same?"][0]
    mode.set_value("Keep the same EMI, tenure changes").run()
    assert not at.exception
