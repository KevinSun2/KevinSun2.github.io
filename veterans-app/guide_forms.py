"""Local, structured answers and review for the guided setup."""

from benefits import dollars, to_cents
from locations import STATE_OPTIONS, state_for_zip
from payroll import FILING_STATUSES, salary_estimate

PAY_FIELDS = ["pay_mode", "tax_zip", "tax_state_override", "salary", "actual_pay", "filing",
              "retirement", "health", "hsa", "posttax"]
BENEFIT_FIELDS = ["income_mode", "rating", "spouse", "parents", "children", "award", "housing", "other_income"]
EXPENSE_NAMES = ["Housing", "Utilities", "Food", "Transportation", "Insurance"]
PAY_MODES = ["Calculate from annual salary", "Enter actual take-home pay"]
VA_MODES = ["Estimate from rating", "Enter my award amount"]
SALARY_FIELDS = ["tax_zip", "tax_state_override", "salary", "filing", "retirement", "health", "hsa", "posttax"]


def choice_label(options, value, default):
    for label, option in options.items():
        if option == value:
            return label
    return default


def batch_fields(mo, fields):
    """Render friendly input labels without the dictionary's internal keys."""
    template = []
    for name in fields:
        template.append("{" + name + "}")
    return mo.ui.batch(mo.md("\n\n".join(template)), fields)


def answer_widgets(mo, section, current):
    fields = {}
    if section == "pay":
        if current.get("pay_mode", PAY_MODES[0]) == PAY_MODES[1]:
            fields["actual_pay"] = mo.ui.number(start=0, step=0.01, value=current.get("actual_pay", 0), label="Monthly take-home from your paystub ($)")
            return fields
        fields["tax_zip"] = mo.ui.text(value=current.get("tax_zip", ""), label="Home/work ZIP for taxes")
        fields["tax_state_override"] = mo.ui.dropdown(options=STATE_OPTIONS, value=choice_label(STATE_OPTIONS, current.get("tax_state_override", ""), "Use ZIP result"), label="State override (optional)")
        fields["filing"] = mo.ui.dropdown(options=FILING_STATUSES, value=choice_label(FILING_STATUSES, current.get("filing", "single"), "Single"), label="Filing status")
        fields["salary"] = mo.ui.number(start=0, step=100, value=current.get("salary", 0), label="Annual gross salary ($)")
        fields["retirement"] = mo.ui.number(start=0, stop=100, step=0.1, value=current.get("retirement", 0), label="Traditional 401(k) (%)")
        for name, label in [("health", "Annual pretax payroll health premiums ($)"),
                            ("hsa", "Annual eligible self-only payroll HSA ($)"),
                            ("posttax", "Annual after-tax payroll deductions ($)")]:
            fields[name] = mo.ui.number(start=0, step=1, value=current.get(name, 0), label=label)
    elif section == "benefits":
        fields["income_mode"] = mo.ui.dropdown(options=VA_MODES, value=current.get("income_mode", VA_MODES[0]), label="VA compensation source")
        fields["rating"] = mo.ui.dropdown(options=list(range(0, 101, 10)), value=current.get("rating", 0), label="Combined VA rating (%)")
        fields["spouse"] = mo.ui.checkbox(value=current.get("spouse", False), label="Dependent spouse")
        fields["parents"] = mo.ui.dropdown(options=[0, 1, 2], value=current.get("parents", 0), label="Dependent parents")
        fields["children"] = mo.ui.number(start=0, stop=20, step=1, value=current.get("children", 0), label="Dependent children under 18")
        for name, label in [("award", "Actual monthly VA award ($); used only in award mode"),
                            ("housing", "Expected GI Bill housing for this month ($)"),
                            ("other_income", "Additional monthly take-home income ($)")]:
            fields[name] = mo.ui.number(start=0, step=0.01, value=current.get(name, 0), label=label)
    elif section == "expenses":
        for name in EXPENSE_NAMES:
            fields[name] = mo.ui.number(start=0, step=0.01, value=current.get("expenses", {}).get(name, 0), label=name + " per month ($)")
    return fields


def validate_frontend_answers(section, values, pay_mode=None):
    """Form validation receives raw dropdown labels before marimo converts them."""
    if not isinstance(values, dict):
        return "Complete the fields before continuing."
    converted = dict(values)
    choices = {"pay_mode": {name: name for name in PAY_MODES},
               "tax_state_override": STATE_OPTIONS, "filing": FILING_STATUSES,
               "income_mode": {name: name for name in VA_MODES},
               "rating": {str(value): value for value in range(0, 101, 10)},
               "parents": {str(value): value for value in (0, 1, 2)}}
    for name, options in choices.items():
        if name not in converted:
            continue
        raw = converted[name]
        if isinstance(raw, list):
            if len(raw) != 1 or not isinstance(raw[0], str) or raw[0] not in options:
                return "Choose a valid option for " + name.replace("_", " ") + "."
            converted[name] = options[raw[0]]
    if pay_mode is not None:
        converted["pay_mode"] = pay_mode
    return validate_answers(section, converted)


def validate_answers(section, values):
    try:
        if not isinstance(values, dict):
            return "Complete the fields before continuing."
        if section == "pay":
            if values.get("pay_mode") not in PAY_MODES or not set(values).issubset(PAY_FIELDS):
                return "Choose a valid pay source."
            if values["pay_mode"] == PAY_MODES[0]:
                if not set(SALARY_FIELDS).issubset(values):
                    return "Complete the salary and deduction fields."
                state = state_for_zip(values["tax_zip"], values["tax_state_override"]) if values["salary"] else None
                salary_estimate(values["salary"], values["filing"], values["retirement"],
                                values["health"], values["hsa"], values["posttax"], state_code=state)
            else:
                to_cents(values.get("actual_pay"))
        elif section == "benefits":
            if set(values) != set(BENEFIT_FIELDS) or values["income_mode"] not in VA_MODES:
                return "Complete the VA and housing fields."
            if values["rating"] not in range(0, 101, 10) or values["parents"] not in (0, 1, 2):
                return "Choose a valid rating and dependent-parent count."
            if type(values["children"]) is not int or not 0 <= values["children"] <= 20 or type(values["spouse"]) is not bool:
                return "Check the dependent entries."
            for name in ("award", "housing", "other_income"):
                to_cents(values[name])
        elif section == "expenses":
            if set(values) != set(EXPENSE_NAMES):
                return "Complete the five standard expense fields."
            for amount in values.values():
                to_cents(amount)
        else:
            return "Choose a valid setup section."
    except (ValueError, TypeError, ArithmeticError, KeyError) as error:
        return str(error) if isinstance(error, ValueError) else "Check the amounts and choices in this section."
    return None


def merged_setup(current, answers):
    """Only confirmed answers can fill fields; preserve unrelated manual entries."""
    result = dict(current)
    for section in ("pay", "benefits", "expenses"):
        if section not in answers:
            continue
        values = answers[section]
        error = validate_answers(section, values)
        if error:
            raise ValueError(error)
        if section == "expenses":
            result["expenses"] = dict(values)
        else:
            result.update(values)
        if section == "benefits":
            result["housing_mode"] = "Enter actual payment"
    return result


def review_rows(answers):
    labels = {"pay_mode": "Pay source", "tax_zip": "Tax ZIP", "tax_state_override": "State override",
              "salary": "Annual gross salary", "actual_pay": "Monthly actual take-home", "filing": "Filing status",
              "retirement": "Traditional 401(k) (%)", "health": "Annual pretax health premiums",
              "hsa": "Annual payroll HSA", "posttax": "Annual after-tax deductions",
              "income_mode": "VA source", "rating": "VA rating (%)", "spouse": "Dependent spouse",
              "parents": "Dependent parents", "children": "Children under 18", "award": "Monthly VA award",
              "housing": "Monthly GI Bill housing", "other_income": "Additional monthly income"}
    money = {"salary", "actual_pay", "health", "hsa", "posttax", "award", "housing", "other_income"}
    rows = []
    for section in ("pay", "benefits", "expenses"):
        for name, value in answers.get(section, {}).items():
            if section == "pay":
                active = SALARY_FIELDS if answers[section]["pay_mode"] == PAY_MODES[0] else ["actual_pay"]
                if name != "pay_mode" and name not in active:
                    continue
            shown = str(value)
            if name in money or section == "expenses":
                shown = dollars(to_cents(value))
            elif name == "filing":
                shown = choice_label(FILING_STATUSES, value, str(value))
            elif name == "tax_state_override":
                shown = choice_label(STATE_OPTIONS, value, "Use ZIP result")
            elif isinstance(value, bool):
                shown = "Yes" if value else "No"
            label = name + " per month" if section == "expenses" else labels[name]
            rows.append({"Section": section.title(), "Field": label, "Your confirmed entry": shown})
    return rows
