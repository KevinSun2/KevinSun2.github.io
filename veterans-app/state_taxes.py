"""Base state income-tax planning estimates, before credits and local taxes.

This is deliberately a rate-schedule model, not a state return or withholding
engine. State-specific omissions are returned with the result for display.
"""

from decimal import Decimal, ROUND_CEILING

from benefits import to_cents
from locations import STATES


def state_tax_base(code, filing, income_wages, retirement, health, hsa,
                   federal_standard, federal_tax, fica_tax, bracket_tax):
    rules = STATES[code]
    notes = []
    wages = income_wages
    if code in ("CA", "NJ"):
        wages += hsa  # These states do not allow the federal HSA exclusion.
    if code == "PA":
        wages += retirement  # PA taxes employee retirement contributions.
    if rules.get("none"):
        return 0, 0, ["No state wage income tax. Federal taxes and any state payroll programs still apply."]
    standard = rules.get("std", {})
    deduction = federal_standard if standard == "federal" else to_cents(standard.get(filing, 0))
    exemption = to_cents(rules.get("exemption", {}).get(filing, 0))
    extra_deduction = 0
    if code == "AL":
        start, maximum, minimum, reduction = (26000, 8500, 5000, 175) if filing == "married" else (26000, 5200, 2500, 135) if filing == "head" else (26000, 3000, 2500, 25)
        steps = max(0, (wages - to_cents(start)) // 50000 + 1)
        deduction = max(to_cents(minimum), to_cents(maximum) - steps * to_cents(reduction))
        extra_deduction = federal_tax
    elif code == "CT":
        maximum, phase_start = {"single": (15000, 30000), "married": (24000, 48000), "head": (19000, 38000)}[filing]
        steps = max(0, int((Decimal(wages - to_cents(phase_start)) / 100000).to_integral_value(rounding=ROUND_CEILING)))
        exemption = max(0, to_cents(maximum) - steps * 100000)
        notes.append("Connecticut estimate excludes the rate phase-out add-back, tax recapture, and personal tax credit.")
    elif code == "MD":
        low, middle, upper = (100000, 125000, 150000) if filing == "single" else (150000, 175000, 200000)
        per_person = 3200 if wages <= to_cents(low) else 1600 if wages <= to_cents(middle) else 800 if wages <= to_cents(upper) else 0
        exemption = to_cents(per_person * (2 if filing == "married" else 1))
    elif code == "MA":
        extra_deduction = min(fica_tax, 200000)  # $2,000 per wage earner; one earner here.
    elif code == "MO":
        notes.append("Missouri estimate excludes the income-dependent federal income-tax deduction.")
    elif code == "OH":
        notes.append("Ohio estimate excludes personal exemptions and credits; local/school district taxes are also excluded.")
    elif code == "SC":
        adjusted = rules["sciad"][filing]
        fraction = max(Decimal(0), Decimal(1) - max(Decimal(0), Decimal(wages - to_cents(adjusted["start"]))) / to_cents(adjusted["span"]))
        deduction = int(Decimal(to_cents(adjusted["amount"])) * fraction)
    elif code == "UT":
        notes.append("Utah estimate is before the taxpayer tax credit; its federal standard deduction is used for that credit, not subtracted from state wages.")
    elif code == "WI":
        maximum, threshold, reduction = rules["wiStd"][filing]
        deduction = max(0, to_cents(maximum) - int(Decimal(max(0, wages - to_cents(threshold))) * Decimal(str(reduction))))
    if code == "OR":
        cap = to_cents(rules["fedDeduct"]["cap"])
        extra_deduction = min(federal_tax, cap)
        notes.append("Oregon estimate does not apply income-related phase-outs of deductions/credits.")
    taxable = max(0, wages - deduction - exemption - extra_deduction)
    if "rate" in rules:
        tax = bracket_tax(taxable, [[None, rules["rate"]]])
    else:
        schedules = rules["brackets"]
        schedule = schedules.get(filing, schedules.get("married") if code == "OR" and filing == "head" else schedules["single"])
        tax = bracket_tax(taxable, schedule)
    if code == "OH" and taxable > to_cents(26050):
        tax += to_cents(rules["base_tax_above_threshold"])
    if code == "VA" and wages < to_cents(23900 if filing == "married" else 11950):
        tax = 0
    if rules.get("approx"):
        notes.append("The published state schedule is marked approximate by the data provider.")
    if rules.get("asof") != 2026:
        notes.append(f"Published state table year: {rules['asof']}; this record has not been independently updated to 2026.")
    if rules.get("locals"):
        notes.append("City, county, occupational, and school district taxes are excluded. ZIP alone cannot determine them.")
    if rules.get("payroll"):
        notes.append("State payroll programs are excluded: " + ", ".join(row["name"] for row in rules["payroll"]) + ".")
    if code != "VA":
        notes.append("Base estimate excludes state credits, dependent/veteran exemptions, and income-related phase-outs or recapture not listed above. Use actual take-home pay when those adjustments matter.")
    return taxable, tax, notes
