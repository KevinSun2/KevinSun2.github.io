"""Session-only custom expense rows and cent-accurate budget aggregation."""

from uuid import uuid4

from benefits import to_cents


def expense_error(value):
    if value is None:
        return None
    if not isinstance(value.get("name"), str) or not value["name"].strip():
        return "Enter an expense name."
    try:
        to_cents(value.get("amount"))
    except (ValueError, TypeError, ArithmeticError):
        return "Enter a nonnegative monthly amount."
    return None


def add_expense(rows, name, amount):
    error = expense_error({"name": name, "amount": amount})
    if error:
        raise ValueError(error)
    return [*rows, {"id": uuid4().hex, "name": name.strip(), "amount_cents": to_cents(amount)}]


def remove_expense(rows, expense_id):
    return [row for row in rows if row["id"] != expense_id]


def combine_expenses(fixed, custom):
    """Combine repeated labels for the chart without losing any expense rows."""
    cents = {name: to_cents(value) for name, value in fixed.items()}
    labels = {name.casefold(): name for name in cents}
    for row in custom:
        label = labels.setdefault(row["name"].casefold(), row["name"])
        cents[label] = cents.get(label, 0) + row["amount_cents"]
    return {name: amount / 100 for name, amount in cents.items()}
