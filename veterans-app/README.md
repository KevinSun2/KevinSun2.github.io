# Veteran Benefits & Savings

A Python, SQL, and marimo app that combines salary take-home, VA compensation,
GI Bill housing, living costs, and public military discount programs.

## Run it

Open a terminal in this `veterans-app` folder:

```powershell
uv sync --frozen
uv run marimo run app.py
```

To edit: `uv run marimo edit app.py`.

```powershell
uv run python check_app.py
uv run python check_finances.py
uv run python check_expenses.py
uv run python check_finances.py --live
```

The final command also queries VA's public service. Ordinary checks work offline.
No VA login, tax account, or API key is required.

## Use it

1. In **Income & benefits**, enter annual gross salary and annual deductions
   under Wages & taxes. Choose a supported filing status. The breakdown shows
   pretax deductions, federal/Virginia income tax, FICA, and take-home pay.
   Alternatively select actual monthly take-home pay for the budget.
2. In the same tab, select a VA rating/dependents or enter the actual award.
3. For housing, choose **Look up VA housing rate**. Enter the training campus ZIP,
   eligibility tier, unrounded pursuit, and payable days, confirm the supported
   eligibility conditions, then submit. Online-only study uses VA's national
   average without a ZIP. Use 30 payable days for a full VA month and zero for a
   break. Actual-payment entry remains available for exceptions and outages.
4. Open **Expenses**. Enter standard Housing, Utilities, Food, Transportation,
   and Insurance costs. For anything else, enter a name and monthly amount, then
   click **Add additional expense**. Repeat to add subscriptions, loan payments,
   pet care, or other personal categories. Each custom row has a Remove button.
   To replace an entry, remove it and add the revised name/amount. Blank names
   and invalid amounts are rejected. The chart combines repeated names while
   retaining every row in the total. Removing one row leaves the others intact.
5. Open **Budget** to see take-home pay plus benefits/additional income, total
   living costs, remaining funds, and the expense chart. Changes update the
   budget automatically. Payroll deductions are already removed from take-home
   pay; do not enter those deductions again as expenses.
6. Search the military discount directory by company, category, or verification.
   Confirm current terms and eligibility with the provider.

All monetary inputs start at zero. Financial inputs are processed only for the
current session and are not written to files, database records, logs, or commits.
Custom expense rows are also session-only and start empty for a new session.
Salary and deductions are never sent to an external tax API or AI service. Only
the training ZIP goes to VA when an in-person housing lookup is submitted.

## Public data and limits

### GI Bill housing: live VA data

`housing.py` reads VA's public GI Bill Comparison Tool data service:

- `https://api.va.gov/v0/gi/calculator_constants`
- `https://api.va.gov/v0/gi/zipcode_rates/{five-digit-school-zip}`

The standard post-2018 base is `mha_rate`; online-only housing uses half
`AVGVABAH`. The result shows VA's data year, dataset publication date, and lookup
date. Rates are fetched on form submission, not on every salary/expense change.
Invalid ZIPs, network failures, or missing response fields produce an explanation
and pause budget totals instead of silently assuming a housing payment.

The estimate supports standard Chapter 33 college housing for veterans off
active duty who first used benefits on/after January 1, 2018. It adjusts for
eligibility tier, pursuit above half time rounded to the nearest tenth, and
payable days in VA's 30-day month. Use actual award entry for protected rates,
transferred benefits, overseas study, other training programs, or adjustments.
Use the **training location**, not your home ZIP. VA determines the final award.
See [VA housing rules](https://www.va.gov/education/benefit-rates/post-9-11-gi-bill-rates/)
and [GI Bill Comparison Tool](https://www.va.gov/education/gi-bill-comparison-tool/).
This is a public reference lookup; it does not import a personal VA account.

### Salary and taxes: 2026 Virginia

`payroll.py` adapts the earlier coursework take-home-pay calculator. The small
`data/tax-rules-2026.json` snapshot carries public rules originally used in that
calculator and checked against linked IRS, SSA, and Virginia sources. No earlier
paycheck records or personal inputs were copied. There is no runtime dependency
on the earlier PaySums API.

Supported scope: one W-2 earner under 50, full-year Virginia residence/work,
standard deduction, no itemized deductions, credits, special deductions, or
additional taxable income. Joint filing assumes a non-earning spouse.
Head-of-household eligibility must be met. Virginia exemptions cover self and,
for joint filing, spouse; dependent exemptions are not included. Virginia's
filing threshold is applied before its rate schedule. Tax estimates use rate
schedules, not return tax-table bands or payroll withholding tables.

Traditional 401(k) reduces income-tax wages but not FICA wages. Eligible
cafeteria-plan health and HSA payroll deductions reduce both. HSA assumes
full-year self-only eligibility with no employer or outside contributions; its
limit must include all contributions. The app rejects excess deductions rather
than capping them silently. Additional Medicare uses the annual filing-status
threshold ($200,000 single/head, $250,000 joint); employer withholding uses
$200,000 regardless of status, so a paycheck can differ.

VA disability compensation and GI Bill housing are excluded from taxable salary.
Income-tax credits and individual circumstances can change actual tax. Monthly
figures average annual estimates over 12 months and round to cents; independently
rounded rows can differ by a cent. This is **2026**, not a 2027 tax projection.
Tax-rule and compensation snapshots require review when the applicable year
changes. Every rule source is linked in the app and JSON snapshot.

### Compensation and discount SQL

`benefits.py` builds a read-only, in-memory SQLite database from three CSVs:

| Table | One row represents |
|---|---|
| compensation_rates | A rating and dependent configuration |
| child_additions | An additional child under 18 at a rating |
| brands | A company in the discount directory |
| categories | A directory category |
| offers | A public discount program with source URL and review date |

Compensation uses the [published VA table](https://www.va.gov/disability/compensation-rates/veteran-rates/):
99 basic rows (including zero) and 8 child additions, effective December 1, 2026,
reviewed December 3, 2026. It covers spouse, up to two dependent parents, and
children under 18. Actual award entry handles other adjustments. This snapshot
is not refreshed by the housing lookup.

Offers join to brands/categories through foreign keys. Search/filter and
compensation queries are parameterized. Import converts 396 basic-rate fields,
8 addition ratings, and 107 dollar amounts; no CSV rows are skipped. Money is
calculated in integer cents. Twenty public discount summaries carry provider
links and review dates; private account pages and redemption codes are not
collected. ID.me/GOVX verification and purchases occur on their sites.

## Planned next

- Mortgage principal, interest, escrow, HOA, and full housing cost.
- Amortization and extra-payment comparisons.
- Other loan balances, rates, payments, and estimated payoff dates.

For now, enter the full housing payment under Housing, and other loan payments
under Transportation or add a custom expense with its own name. Detailed loan tracking is not built yet.

## Deployment and reference maintenance

The root `render.yaml` runs this folder as a Python web service. GitHub Pages
serves the project introduction; an interactive hosted deployment is still
pending. The lockfile reuses coursework package versions and is validated with
`uv lock --check --offline`. Code/cell tests run in the coursework environment;
a fresh installation and a live Render deployment need separate verification.

To update compensation, discounts, or taxes: review their linked official
sources, update the reference values and dates, run all three check scripts, and
commit the reviewed change. Do not relabel 2026 tax rules as a later year.
Keep credentials in ignored local environment files, never in source control.
