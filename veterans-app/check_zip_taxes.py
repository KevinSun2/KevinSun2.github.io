"""Check local ZIP/state selection and its effect on the actual budget cells."""

import runpy
from pathlib import Path

from locations import STATES, ZIP_STATES, state_for_zip
from payroll import salary_estimate

assert len(STATES) == 51
assert len(ZIP_STATES) == 40977
for zipcode, state in {"02457": "MA", "22923": "VA", "10001": "NY", "75001": "TX", "33101": "FL", "20001": "DC", "94102": "CA", "03801": "NH"}.items():
    assert state_for_zip(zipcode) == state
assert state_for_zip("", "TX") == "TX"
assert state_for_zip("00000", "VA") == "VA"
for invalid in ("", "2457", "00000", "12345-1234", "' OR 1=1 --"):
    try:
        state_for_zip(invalid)
    except ValueError:
        continue
    raise AssertionError("Invalid/unknown ZIP was silently accepted.")
ZIP_STATES["00000"] = ["VA", "MA"]
try:
    state_for_zip("00000")
except ValueError:
    pass
else:
    raise AssertionError("Ambiguous ZIP was guessed.")
finally:
    del ZIP_STATES["00000"]

va = salary_estimate(80000, retirement_percent=5, health=1200, hsa=1000, state_code="VA")
tx = salary_estimate(80000, retirement_percent=5, health=1200, hsa=1000, state_code="TX")
assert va["state_cents"] == 342940
assert tx["state_cents"] == 0
assert tx["net_cents"] - va["net_cents"] == 342940
assert tx["federal_cents"] == va["federal_cents"]  # state selection doesn't change federal tax
ma = salary_estimate(80000, state_code="MA")
assert ma["state_taxable_cents"] == 7360000  # wages - $4,400 exemption - $2,000 FICA deduction
assert ma["state_cents"] == 368000
pa = salary_estimate(80000, retirement_percent=5, state_code="PA")
assert pa["state_cents"] == 245600  # PA taxes the employee's 401(k) contribution
assert salary_estimate(80000, state_code="NH")["state_cents"] == 0
for code in STATES:
    for status in ("single", "married", "head"):
        result = salary_estimate(80000, filing=status, state_code=code)
        assert 0 <= result["state_cents"] <= result["gross_cents"]
        assert result["state_code"] == code
        assert result["net_cents"] == result["gross_cents"] - result["taxes_cents"]
assert salary_estimate(0, state_code=None)["net_cents"] == 0
try:
    salary_estimate(80000, state_code=None)
except ValueError:
    pass
else:
    raise AssertionError("Positive salary used an unstated default tax state.")
print("ZIP/state: leading zeros, unknown/ambiguous codes, override, 51 jurisdictions, and state-specific base-tax spot checks PASS.")

app = runpy.run_path(str(Path(__file__).parent / "app.py"))["app"]
_, defaults = app.run()
keys = ["actual_pay", "filing", "health", "hsa", "pay_mode", "posttax", "retirement", "salary",
        "tax_zip", "tax_state_override"]
inputs = {key: defaults[key] for key in keys}
inputs["salary"]._update(80000)
inputs["tax_zip"]._update("22923")
_, virginia = app.run(defs=inputs)
assert virginia["tax_state"] == "VA" and virginia["monthly_totals"] is not None
inputs["tax_zip"]._update("75001")
_, texas = app.run(defs=inputs)
assert texas["tax_state"] == "TX"
assert texas["monthly_totals"]["income_cents"] > virginia["monthly_totals"]["income_cents"]
inputs["tax_zip"]._update("00000")
_, unknown = app.run(defs=inputs)
assert unknown["tax_state"] is None and unknown["monthly_totals"] is None
inputs["tax_state_override"]._update(["Massachusetts"])
_, override = app.run(defs=inputs)
assert override["tax_state"] == "MA" and override["monthly_totals"] is not None
assert override["salary"].value == 80000
inputs["tax_state_override"]._update(["Use ZIP result"])
inputs["pay_mode"]._update(["Enter actual take-home pay"])
inputs["actual_pay"]._update(4000)
_, actual = app.run(defs=inputs)
assert actual["monthly_totals"]["income_cents"] == 400000
print("Marimo: changing ZIP changes state/budget, unknown ZIP pauses estimates, override restores totals, actual-pay mode remains usable. PASS.")
