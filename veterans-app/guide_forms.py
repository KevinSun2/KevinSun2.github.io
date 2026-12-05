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
            if not set(values).issubset(BENEFIT_FIELDS) or values.get("income_mode") not in VA_MODES:
                return "Complete the VA and housing fields."
            if values["income_mode"] == VA_MODES[0]:
                if values["rating"] not in range(0, 101, 10) or values["parents"] not in (0, 1, 2):
                    return "Choose a valid rating and dependent-parent count."
                if type(values["children"]) is not int or not 0 <= values["children"] <= 20 or type(values["spouse"]) is not bool:
                    return "Check the dependent entries."
            else:
                to_cents(values["award"])
            if "housing" in values:
                to_cents(values["housing"])
            to_cents(values["other_income"])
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
        if section == "benefits" and "housing" in values:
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
