"""Check custom expense entry/removal through the actual marimo callbacks."""

import runpy
from pathlib import Path

from expenses import add_expense, combine_expenses, expense_error, remove_expense

assert expense_error({"name": "  ", "amount": 5}) == "Enter an expense name."
for invalid in (-1, "NaN", "Infinity"):
    assert expense_error({"name": "Example", "amount": invalid}) is not None
    try:
        add_expense([], "Example", invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid custom expense was accepted.")
original = []
rows = add_expense(original, " Pet care ", "75.25")
rows = add_expense(rows, "Pet care", "24.75")
rows = add_expense(rows, "food", "10.00")
assert original == []
assert len({row["id"] for row in rows}) == 3
assert combine_expenses({"Food": 40}, rows) == {"Food": 50, "Pet care": 100}
remaining = remove_expense(rows, rows[0]["id"])
assert len(rows) == 3 and len(remaining) == 2
assert combine_expenses({"Food": 40}, remaining) == {"Food": 50, "Pet care": 24.75}
assert combine_expenses({}, add_expense([], "Cents", "0.10") + add_expense([], "Cents", "0.20")) == {"Cents": 0.3}
print("Custom expenses: validation, cents, duplicate labels, and independent removal PASS.")

app = runpy.run_path(str(Path(__file__).parent / "app.py"))["app"]
_, defaults = app.run()
assert "Other expenses" not in defaults["expense_inputs"]
form = defaults["custom_expense_form"]
form._update({"name": "Pet care", "amount": 75.25})
form._update({"name": "Pet care", "amount": 24.75})
form._update({"name": "food", "amount": 10})
form._update(None)  # clearing the form does not create an extra row
state = {key: defaults[key] for key in ("get_custom_expenses", "set_custom_expenses")}
assert len(state["get_custom_expenses"]()) == 3
defaults["expense_inputs"]["Food"]._update(40)
overrides = {**state, "expense_inputs": defaults["expense_inputs"]}
_, added = app.run(defs=overrides)
assert added["monthly_totals"]["expense_cents"] == 15000
assert added["monthly_totals"]["remaining_cents"] == -15000
assert added["monthly_expenses"]["Pet care"] == 100
added["delete_custom_expense"](state["get_custom_expenses"]()[0]["id"])
_, removed = app.run(defs=overrides)
assert removed["monthly_totals"]["expense_cents"] == 7475
assert removed["expense_inputs"]["Food"].value == 40
assert len(state["get_custom_expenses"]()) == 2
for row in list(state["get_custom_expenses"]()):
    removed["delete_custom_expense"](row["id"])
_, cleared = app.run(defs=overrides)
assert cleared["monthly_totals"]["expense_cents"] == 4000
assert state["get_custom_expenses"]() == []
_, separate_session = app.run()
assert separate_session["get_custom_expenses"]() == []
print("Marimo: form callbacks add expenses, deletion updates budget, base amounts persist, and a new session starts empty. PASS.")
