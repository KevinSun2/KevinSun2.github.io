# Veteran Benefits & Savings

A small Python and SQL app for veterans planning a monthly budget and finding public military discount programs.

**Main question:** How do my VA compensation, expected GI Bill housing payment, and other income cover my monthly expenses?

## Run it

Open a terminal in this `veterans-app` folder:

```powershell
uv sync --frozen
uv run marimo run app.py
```

To edit the notebook, use `uv run marimo edit app.py`. To run the checks, use `uv run python check_app.py`.

## What the first version does

- Looks up ordinary basic VA compensation from the published 2027 table, effective December 1, 2026.
- Handles spouse, zero to two dependent parents, and children under 18, including additional-child amounts.
- Lets users enter their actual award instead when another adjustment applies.
- Links to [VA's GI Bill Comparison Tool](https://www.va.gov/education/gi-bill-comparison-tool/). Users enter its housing estimate for the month they are budgeting. The app does not automatically import calculator results or calculate MHA from ZIP code.
- Adds VA income, the entered housing payment, and other take-home income, then subtracts six expense categories and charts the expenses.
- Searches 20 public military discount program summaries with category and verification filters. Each offer has its own source URL and review date. Users visit the provider to verify eligibility, see current terms, and redeem.

All inputs start at zero. Personal inputs remain in the session. This version has no AI calls, login, personal-data storage, or API-key requirement.

## Data and SQL

The app builds a read-only SQLite database in memory from three CSV files:

| Table | One row represents | Source |
|---|---|---|
| compensation_rates | One combined rating and dependent configuration | VA basic compensation table |
| child_additions | The additional monthly amount for one extra child under 18 at a rating | VA added-amounts table |
| brands | One company listed in the directory | Discounts CSV |
| categories | One directory category | Discounts CSV |
| offers | One public military discount program | Provider page linked in each record |

Offers join to brands and categories by foreign keys. A parameterized SQL query searches company/offer text and filters categories and verification methods. Compensation is a parameterized lookup; the additional-child amount is added in Python. Monetary amounts use whole cents so sums do not lose pennies.

The import converts 396 basic-rate fields and 8 addition ratings to integers, and 107 dollar amounts to cents. No CSV rows are skipped. `INSERT OR IGNORE` reuses existing brand/category names; it does not discard offers.

## Sources and limits

- [VA compensation table](https://www.va.gov/disability/compensation-rates/veteran-rates/): 99 basic rows, including a zero-payment baseline, and 8 under-18 child additions. Reviewed December 3, 2026. The effective date is displayed in the app.
- [VA GI Bill Comparison Tool](https://www.va.gov/education/gi-bill-comparison-tool/): external housing estimate; enter 0 for a break or another month without housing payments, and account for partial months in the entered figure.
- `data/discounts.csv`: 20 short, manually reviewed public-program summaries, reviewed December 3, 2026. A source link is not an endorsement or a guarantee of a particular savings amount. Some providers require sign-in or verification to see the current offer.

This is an independent student planning tool. Actual compensation can involve school-age adult children, special monthly compensation, Aid and Attendance, or other adjustments outside this basic lookup. Use the actual award amount for those situations. VA makes the final benefits determination.

## Update the reference data

1. Open the source linked above or in each offer row.
2. Update the CSV values and review dates; keep the rate label and effective date consistent in `benefits.py` and `app.py`.
3. Run `uv run python check_app.py` and compare changed compensation rows directly with the VA source before committing.

## Publish on Render

The repository's root `render.yaml` points Render to this folder. Use a Render Blueprint from this repository, then review its proposed free web service. The build command is `uv sync --frozen --no-dev`; the start command runs marimo in read-only app mode on Render's assigned port. GitHub Pages serves the personal website and project introduction, not the Python application.

The checked-in `uv.lock` reuses the coursework's resolved package versions; it was validated with `uv lock --check --offline`. The application was tested in that coursework environment. A fresh installation and live Render deployment still need verification in an environment with package-registry access.

After Render provides the app URL, add it to this project's introduction and the personal homepage. No API key is needed to deploy this version. `.env.example` reserves an optional future OpenRouter setting; real keys belong only in an ignored local `.env` or hosting environment variables.
