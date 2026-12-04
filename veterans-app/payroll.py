"""Annual salary planning, adapted from projects/mp2/take-home-pay-calculator.py.

Public tax rules are loaded locally. Salary and deductions never go to a tax API.
"""

import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from benefits import to_cents

TAX_RULES = json.loads((Path(__file__).parent / "data/tax-rules-2026.json").read_text(encoding="utf-8"))
FILING_STATUSES = {"Single": "single", "Married filing jointly (one earner)": "married",
                   "Head of household": "head"}


def progressive_tax(taxable_cents, brackets):
    total, lower = Decimal(0), 0
    for ceiling, rate in brackets:
        upper = taxable_cents if ceiling is None else to_cents(ceiling)
        portion = max(0, min(taxable_cents, upper) - lower)
        total += Decimal(portion) * Decimal(str(rate))
        if taxable_cents <= upper:
            break
        lower = upper
    return int(total.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def salary_estimate(salary=0, filing="single", retirement_percent=0,
                    health=0, hsa=0, posttax=0):
    """2026, full-year Virginia, one W-2 earner under 50, standard deduction.

Health and HSA must be eligible cafeteria-plan payroll deductions. HSA assumes
full-year self-only eligibility, with no employer or other contributions.
Credits, itemized deductions and other income are outside this estimate.
"""
    if filing not in FILING_STATUSES.values():
        raise ValueError("Choose a supported filing status.")
    gross, health, hsa, posttax = map(to_cents, (salary, health, hsa, posttax))
    percent = Decimal(str(retirement_percent))
    if not percent.is_finite() or not 0 <= percent <= 100:
        raise ValueError("Traditional 401(k) contribution must be from 0% to 100%.")
    retirement = int((Decimal(gross) * percent / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    federal, state = TAX_RULES["federal"], TAX_RULES["virginia"]
    if retirement > to_cents(federal["k401Limit"]):
        raise ValueError("The 2026 under-50 employee 401(k) limit is $24,500. Lower the contribution percentage.")
    if hsa > to_cents(federal["hsaLimit"]["single"]):
        raise ValueError("The 2026 self-only HSA limit is $4,400, including employer contributions.")
    pretax = retirement + health + hsa
    if pretax > gross:
        raise ValueError("Pretax deductions cannot exceed annual salary.")
    income_wages = gross - pretax
    fica_wages = gross - health - hsa  # Traditional 401(k) does not reduce FICA.
    federal_taxable = max(0, income_wages - to_cents(federal["std"][filing]))
    state_taxable = max(0, income_wages - to_cents(state["std"][filing])
                        - to_cents(state["exemption"][filing]))
    federal_tax = progressive_tax(federal_taxable, federal["brackets"][filing])
    state_tax = 0
    if income_wages >= to_cents(state["filing_threshold"][filing]):
        state_tax = progressive_tax(state_taxable, state["brackets"]["single"])
    social = int((Decimal(min(fica_wages, to_cents(federal["ss"]["wageBase"])))
                  * Decimal(str(federal["ss"]["rate"]))).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    # Estimate annual liability by filing status. Employer withholding uses $200k
    # regardless of filing status, so actual paychecks may differ for joint filers.
    additional_threshold = 250000 if filing == "married" else 200000
    medicare = Decimal(fica_wages) * Decimal(str(federal["medicare"]["rate"]))
    medicare += Decimal(max(0, fica_wages - to_cents(additional_threshold))) * Decimal(str(federal["medicare"]["addlRate"]))
    medicare = int(medicare.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    taxes = federal_tax + state_tax + social + medicare
    net = gross - pretax - taxes - posttax
    if net < 0:
        raise ValueError("Deductions and estimated taxes exceed salary. Check the annual amounts.")
    return {"gross_cents": gross, "retirement_cents": retirement,
            "health_cents": health, "hsa_cents": hsa, "pretax_cents": pretax,
            "federal_cents": federal_tax, "state_cents": state_tax,
            "social_cents": social, "medicare_cents": medicare,
            "taxes_cents": taxes, "posttax_cents": posttax, "net_cents": net,
            "federal_taxable_cents": federal_taxable, "state_taxable_cents": state_taxable}


def monthly_cents(annual_cents):
    return int((Decimal(annual_cents) / 12).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
