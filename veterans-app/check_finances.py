"""Fictional budget examples and public-reference checks; no personal records.

uv run python check_finances.py          # deterministic offline checks
uv run python check_finances.py --live   # also query public VA endpoints
"""

import runpy
import sys
from pathlib import Path
from unittest.mock import patch

from housing import fetch_housing_reference, housing_cents, parse_reference
from payroll import monthly_cents, salary_estimate

# Independent hand calculation: $80k salary, $4k 401(k), $1,200 health,
# $1,000 HSA -> $73,800 income-tax wages and $77,800 FICA wages.
pay = salary_estimate(80000, retirement_percent=5, health=1200, hsa=1000)
assert pay["federal_cents"] == 740600  # 1240 + 4560 + 7300 * .22
assert pay["state_cents"] == 342940  # 720 + (64120 - 17000) * .0575
assert pay["social_cents"] == 482360
assert pay["medicare_cents"] == 112810
assert pay["net_cents"] == 5701290
assert monthly_cents(pay["net_cents"]) == 475108
assert salary_estimate(11949)["state_cents"] == 0
assert salary_estimate(11950)["state_cents"] == 4540
assert salary_estimate()["net_cents"] == 0
baseline = salary_estimate(80000)
retirement = salary_estimate(80000, retirement_percent=5)
assert baseline["social_cents"] == retirement["social_cents"]
assert baseline["medicare_cents"] == retirement["medicare_cents"]
assert baseline["federal_cents"] > retirement["federal_cents"]
assert salary_estimate(250000)["social_cents"] == 1143900
assert salary_estimate(250000)["medicare_cents"] == 407500
assert salary_estimate(250000, filing="married")["medicare_cents"] == 362500
for arguments in ({"salary": -1}, {"salary": "NaN"}, {"salary": 30000, "retirement_percent": 100},
                  {"salary": 10000, "hsa": 4401}, {"salary": 100, "health": 101},
                  {"salary": 100, "posttax": 100}, {"retirement_percent": "Infinity"}):
    try:
        salary_estimate(**arguments)
    except ValueError:
        continue
    raise AssertionError(f"Invalid deduction accepted: {arguments}")
print("Salary: hand-calculated federal/VA/FICA/net example, low-income threshold, 401(k), SS cap, Medicare filing status, and deduction limits PASS.")

assert housing_cents(479100, 100, 100, 30) == 479100
assert housing_cents(479100, 80, 75, 15) == 153312  # 75% pursuit rounds to 80%
assert housing_cents(479100, 100, 50, 30) == 0
assert housing_cents(479100, 100, 50.1, 30) == 239550
assert housing_cents(479100, 100, 100, 0) == 0
assert housing_cents(479100, 100, 100, 30, eligible=False) == 0

# Minimal contract fixture uses public reference fields, not a user account.
constants = {"data": [{"attributes": {"name": "AVGVABAH", "value": 2396}},
                      {"attributes": {"name": "FISCALYEAR", "value": 2026}}],
             "meta": {"version": {"created_at": "2026-12-02T16:29:49.080Z"}}}
zip_payload = {"data": {"attributes": {"zip_code": "02457", "mha_rate": 4791,
                                        "mha_name": "BOSTON, MA"}}}
assert parse_reference(constants, zip_payload, "02457")["base_cents"] == 479100
assert parse_reference(constants)["base_cents"] == 119800
for bad in ({}, {"data": None}, {"data": {"attributes": {"zip_code": "11111"}}}):
    try:
        parse_reference(constants, bad, "02457")
    except ValueError:
        continue
    raise AssertionError("Malformed VA data was accepted.")
calls = []

def reader(url):
    calls.append(url)
    return constants if url.endswith("calculator_constants") else zip_payload

assert fetch_housing_reference("02457", reader=reader)["base_cents"] == 479100
assert calls[-1].endswith("/02457")  # leading zero survives
calls.clear()
assert fetch_housing_reference(online=True, reader=reader)["base_cents"] == 119800
assert len(calls) == 1
try:
    fetch_housing_reference("2457", reader=reader)
except ValueError:
    pass
else:
    raise AssertionError("Invalid ZIP accepted.")
print("Housing: eligibility/pursuit, half-time exclusion, partial month/break, online average, ZIP validation, and malformed responses PASS.")

notebook = runpy.run_path(str(Path(__file__).parent / "app.py"))["app"]
_, defaults = notebook.run()
salary_keys = ["actual_pay", "filing", "health", "hsa", "pay_mode", "posttax", "retirement", "salary", "tax_zip", "tax_state_override"]
salary_inputs = {key: defaults[key] for key in salary_keys}
salary_inputs["tax_zip"]._update("22923")
salary_inputs["salary"]._update(80000)
salary_inputs["retirement"]._update(5)
salary_inputs["health"]._update(1200)
salary_inputs["hsa"]._update(1000)
_, calculated = notebook.run(defs=salary_inputs)
assert calculated["salary_income_cents"] == 475108
assert calculated["monthly_totals"]["income_cents"] == 475108
salary_inputs["retirement"]._update(100)
_, invalid = notebook.run(defs=salary_inputs)
assert invalid["monthly_totals"] is None
print("Marimo: fictional salary reaches budget; invalid deductions pause totals. PASS.")

benefit_keys = ["award", "children", "expense_inputs", "housing", "housing_form", "housing_mode",
                "income_mode", "other_income", "parents", "rating", "spouse"]
benefit_inputs = {key: defaults[key] for key in benefit_keys}
benefit_inputs["housing_mode"]._update(["Look up VA housing rate"])
benefit_inputs["housing_form"]._update({"zip": "02457", "online": False, "eligibility": ["80"],
                                       "pursuit": 75, "days": 15, "eligible": True})
with patch("housing.fetch_housing_reference", return_value=parse_reference(constants, zip_payload, "02457")):
    _, housing_budget = notebook.run(defs=benefit_inputs)
assert housing_budget["housing_amount_cents"] == 153312
assert housing_budget["monthly_totals"]["income_cents"] == 153312
with patch("housing.fetch_housing_reference", side_effect=ValueError("VA unavailable")):
    _, unavailable = notebook.run(defs=benefit_inputs)
assert unavailable["housing_amount_cents"] is None
assert unavailable["monthly_totals"] is None
print("Marimo: submitted VA lookup reaches budget; service errors pause totals. PASS.")

salary_inputs["retirement"]._update(5)
benefit_inputs["rating"]._update(["60"])
benefit_inputs["expense_inputs"]["Housing"]._update(1600)
benefit_inputs["expense_inputs"]["Food"]._update(400)
with patch("housing.fetch_housing_reference", return_value=parse_reference(constants, zip_payload, "02457")):
    _, combined = notebook.run(defs={**salary_inputs, **benefit_inputs})
assert combined["payroll"]["taxes_cents"] == 1678710  # benefits do not enter taxable wages
assert combined["monthly_totals"] == {"income_cents": 777088, "expense_cents": 200000,
                                      "remaining_cents": 577088}
print("Combined budget: net salary + VA + prorated MHA - living costs; benefits excluded from salary taxes. PASS.")

if "--live" in sys.argv:
    live = fetch_housing_reference("02457")
    online = fetch_housing_reference(online=True)
    assert live["base_cents"] > 0 and live["area"] and live["year"] >= 2026
    assert online["base_cents"] > 0
    try:
        fetch_housing_reference("00000")
    except ValueError:
        pass
    else:
        raise AssertionError("VA unexpectedly returned a rate for 00000.")
    print(f"Live public VA service: campus ZIP, online rate and nonexistent ZIP PASS; data year {live['year']}.")
