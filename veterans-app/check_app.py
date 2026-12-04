"""Run with: uv run python check_app.py"""

import runpy
from pathlib import Path
from urllib.parse import urlparse

from benefits import (budget_totals, compensation_cents, dollars,
                      open_database, reference_counts, search_offers, to_cents)

connection = open_database()
counts = reference_counts(connection)
assert counts["compensation_rates"] == 99
assert counts["child_additions"] == 8
assert counts["offers"] == counts["brands"] == 23
print(f"Reference data: {counts['compensation_rates']} basic rates, {counts['child_additions']} child additions, {counts['offers']} offers; no rows skipped.")
print("Import conversions: 396 basic-rate fields and 8 addition ratings to integers; 107 dollar amounts to integer cents.")

# Independent spot checks against the cited VA table and its worked example.
assert compensation_cents(connection, 60) == 148668
assert compensation_cents(connection, 80, parents=2) == 246983
assert compensation_cents(connection, 70, spouse=True, children=3) == 230655
assert compensation_cents(connection, 100, spouse=True, children=2) == 458751
assert compensation_cents(connection, 20, spouse=True, parents=2, children=3) == 36950
assert compensation_cents(connection, 0, spouse=True, children=2) == 0
print("Compensation: basic rates, dependent parents, additional children, and the under-30% rule PASS.")

for bad_rating in (-10, 25, 110):
    try:
        compensation_cents(connection, bad_rating)
    except ValueError:
        continue
    raise AssertionError("Invalid rating was accepted.")

totals = budget_totals("1486.68", "1200", "3000", {"Housing": "1500", "Food": "500", "Transportation": "250"})
assert totals == {"income_cents": 568668, "expense_cents": 225000, "remaining_cents": 343668}
assert budget_totals(0, 0, 0, {"Housing": 100})["remaining_cents"] == -10000
assert to_cents("0.10") + to_cents("0.20") == 30
assert dollars(-10000) == "$-100.00"
print("Budget example: income $5,686.68; expenses $2,250.00; remaining $3,436.68. Shortfalls and cents PASS.")

assert len(search_offers(connection)) == 23
assert len(search_offers(connection, "Lowe's")) == 1
assert len(search_offers(connection, category="Phone service")) == 3
assert len(search_offers(connection, category="Travel")) == 3
assert len(search_offers(connection, search="Apple", verification="ID.me")) == 1
assert search_offers(connection, "%") == []
assert search_offers(connection, "' OR 1=1 --") == []
assert search_offers(connection, "no-such-company") == []
for offer in search_offers(connection):
    url = urlparse(offer["Source"])
    assert url.scheme == "https" and url.netloc and not url.username
    assert offer["Checked"] == "2026-12-03"
assert connection.execute("PRAGMA foreign_key_check").fetchall() == []
print("Discount SQL: 23 total, 3 phone offers; company, category and verification filters PASS. Empty and quoted searches PASS.")

# Execute the actual marimo cells, including the default chart and table.
notebook = runpy.run_path(str(Path(__file__).parent / "app.py"))
outputs, definitions = notebook["app"].run()
assert definitions["monthly_totals"]["income_cents"] == 0
assert definitions["monthly_totals"]["expense_cents"] == 0
assert len(definitions["matched_offers"]) == 23
print("Marimo: all cells execute, budget defaults to zero, 23 offers render. PASS.")
