"""Small, read-only database and calculations for the veterans class project."""

import csv
import sqlite3
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

DATA_DIR = Path(__file__).parent / "data"
VA_SOURCE = "https://www.va.gov/disability/compensation-rates/veteran-rates/"
GI_BILL_TOOL = "https://www.va.gov/education/gi-bill-comparison-tool/"
RATE_LABEL = "2027 basic rates, effective December 1, 2026"


def to_cents(value):
    """Keep money in whole cents so adding amounts does not lose pennies."""
    amount = Decimal(str(value))
    if not amount.is_finite() or amount < 0:
        raise ValueError("Enter a finite, nonnegative amount.")
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def dollars(cents):
    return f"${Decimal(cents) / 100:,.2f}"


def open_database():
    """Build an in-memory SQLite database from the public reference CSVs."""
    connection = sqlite3.connect(":memory:", check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.executescript("""
        CREATE TABLE compensation_rates (
            rating INTEGER, spouse INTEGER, parents INTEGER, has_child INTEGER,
            monthly_cents INTEGER NOT NULL CHECK(monthly_cents >= 0),
            PRIMARY KEY (rating, spouse, parents, has_child)
        );
        CREATE TABLE child_additions (
            rating INTEGER PRIMARY KEY, monthly_cents INTEGER NOT NULL
        );
        CREATE TABLE categories (
            category_id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE brands (
            brand_id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE offers (
            offer_id INTEGER PRIMARY KEY,
            brand_id INTEGER NOT NULL REFERENCES brands(brand_id),
            category_id INTEGER NOT NULL REFERENCES categories(category_id),
            description TEXT NOT NULL, eligibility TEXT NOT NULL,
            verification TEXT NOT NULL, source_url TEXT NOT NULL,
            checked_on TEXT NOT NULL
        );
    """)
    with (DATA_DIR / "compensation_rates.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            connection.execute(
                "INSERT INTO compensation_rates VALUES (?, ?, ?, ?, ?)",
                (int(row["rating"]), int(row["spouse"]), int(row["parents"]),
                 int(row["has_child"]), to_cents(row["monthly_amount"])),
            )
    with (DATA_DIR / "child_additions.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            connection.execute("INSERT INTO child_additions VALUES (?, ?)",
                               (int(row["rating"]), to_cents(row["monthly_amount"])))
    with (DATA_DIR / "discounts.csv").open(newline="", encoding="utf-8") as source:
        for row in csv.DictReader(source):
            connection.execute("INSERT OR IGNORE INTO brands(name) VALUES (?)", (row["company"],))
            connection.execute("INSERT OR IGNORE INTO categories(name) VALUES (?)", (row["category"],))
            brand_id = connection.execute("SELECT brand_id FROM brands WHERE name = ?", (row["company"],)).fetchone()[0]
            category_id = connection.execute("SELECT category_id FROM categories WHERE name = ?", (row["category"],)).fetchone()[0]
            connection.execute("""
                INSERT INTO offers(brand_id, category_id, description, eligibility,
                                   verification, source_url, checked_on)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (brand_id, category_id, row["offer"], row["eligibility"],
                  row["verification"], row["source_url"], row["checked_on"]))
    connection.commit()
    connection.execute("PRAGMA query_only = ON")
    return connection


def compensation_cents(connection, rating, spouse=False, parents=0, children=0):
    """Estimate ordinary basic compensation; children here means under 18."""
    if rating not in range(0, 101, 10):
        raise ValueError("Choose a combined rating in steps of 10, from 0 to 100.")
    if parents not in (0, 1, 2) or not isinstance(children, int) or children < 0:
        raise ValueError("Choose 0 to 2 dependent parents and a whole number of children.")
    if rating < 30:
        spouse, parents, children = False, 0, 0
    row = connection.execute("""
        SELECT monthly_cents FROM compensation_rates
        WHERE rating = ? AND spouse = ? AND parents = ? AND has_child = ?
    """, (rating, int(spouse), parents, int(children > 0))).fetchone()
    if row is None:
        raise ValueError("No published basic rate is loaded for this combination.")
    total = row["monthly_cents"]
    if children > 1:
        extra = connection.execute("SELECT monthly_cents FROM child_additions WHERE rating = ?", (rating,)).fetchone()[0]
        total += (children - 1) * extra
    return total


def budget_totals(va_amount, housing_amount, other_income, expenses):
    income = to_cents(va_amount) + to_cents(housing_amount) + to_cents(other_income)
    expense_total = 0
    for amount in expenses.values():
        expense_total += to_cents(amount)
    return {"income_cents": income, "expense_cents": expense_total,
            "remaining_cents": income - expense_total}


def search_offers(connection, search="", category="All categories", verification="All methods"):
    # Parameters keep user input separate from SQL. instr treats % and _ literally.
    cursor = connection.execute("""
        SELECT b.name AS Company, c.name AS Category, o.description AS Offer,
               o.eligibility AS Eligibility, o.verification AS Verification,
               o.source_url AS Source, o.checked_on AS Checked
        FROM offers AS o
        JOIN brands AS b ON b.brand_id = o.brand_id
        JOIN categories AS c ON c.category_id = o.category_id
        WHERE (? = 'All categories' OR c.name = ?)
          AND (? = 'All methods' OR o.verification = ?)
          AND (? = '' OR instr(lower(b.name || ' ' || o.description || ' ' || o.eligibility), lower(?)) > 0)
        ORDER BY b.name
    """, (category, category, verification, verification, search.strip(), search.strip()))
    result = []
    for row in cursor.fetchall():
        result.append(dict(row))
    return result


def reference_counts(connection):
    counts = {}
    for table in ("compensation_rates", "child_additions", "categories", "brands", "offers"):
        counts[table] = connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    return counts
