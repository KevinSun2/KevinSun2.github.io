import marimo

__generated_with = "0.24.2"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from pathlib import Path
    import html
    import altair as alt
    import marimo as mo
    import polars as pl

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from benefits import (GI_BILL_TOOL, RATE_LABEL, VA_SOURCE, budget_totals,
                          compensation_cents, dollars, open_database,
                          reference_counts, search_offers)
    return (GI_BILL_TOOL, RATE_LABEL, VA_SOURCE, alt, budget_totals,
            compensation_cents, dollars, html, mo, open_database, pl,
            reference_counts, search_offers)


@app.cell
def _(open_database):
    database = open_database()
    return (database,)


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    # Veteran Benefits & Savings
    Plan a monthly budget with VA income, your GI Bill housing estimate,
    and a directory of military discount programs.

    Your entries stay in this session. Start with your own numbers; all fields default to zero.
    """)
    return


@app.cell
def _(mo):
    rating = mo.ui.dropdown(options=list(range(0, 101, 10)), value=0, label="Combined VA rating (%)")
    spouse = mo.ui.checkbox(value=False, label="Dependent spouse")
    parents = mo.ui.dropdown(options=[0, 1, 2], value=0, label="Dependent parents")
    children = mo.ui.number(start=0, stop=20, step=1, value=0, label="Dependent children under 18")
    income_mode = mo.ui.dropdown(options=["Estimate from rating", "Enter my award amount"], value="Estimate from rating", label="VA income source")
    award = mo.ui.number(start=0, step=0.01, value=0, label="Actual monthly VA award ($)")
    housing = mo.ui.number(start=0, step=0.01, value=0, label="GI Bill housing for the month you are budgeting ($)")
    other_income = mo.ui.number(start=0, step=0.01, value=0, label="Other monthly take-home income ($)")
    expense_inputs = {}
    for _category in ["Housing", "Utilities", "Food", "Transportation", "Insurance", "Other expenses"]:
        expense_inputs[_category] = mo.ui.number(start=0, step=0.01, value=0, label=f"{_category} ($)")
    return (award, children, expense_inputs, housing, income_mode, other_income,
            parents, rating, spouse)


@app.cell
def _(award, budget_totals, children, compensation_cents, database, expense_inputs,
      housing, income_mode, other_income, parents, rating, spouse):
    estimated_va = compensation_cents(database, rating.value, spouse.value, parents.value, int(children.value or 0))
    monthly_va = estimated_va / 100
    if income_mode.value == "Enter my award amount":
        monthly_va = award.value or 0
    monthly_expenses = {}
    for _name, _widget in expense_inputs.items():
        monthly_expenses[_name] = _widget.value or 0
    monthly_totals = budget_totals(monthly_va, housing.value or 0, other_income.value or 0, monthly_expenses)
    return estimated_va, monthly_expenses, monthly_totals, monthly_va


@app.cell
def _(alt, monthly_expenses, pl):
    _rows = []
    for _name, _amount in monthly_expenses.items():
        _rows.append({"Category": _name, "Monthly expense": _amount})
    expense_chart = alt.Chart(pl.DataFrame(_rows)).mark_bar(color="#18665c").encode(
        x=alt.X("Monthly expense:Q", title="Monthly expenses ($)"),
        y=alt.Y("Category:N", sort="-x", title=None),
        tooltip=["Category:N", alt.Tooltip("Monthly expense:Q", format="$,.2f")],
    ).properties(height=250)
    return (expense_chart,)


@app.cell
def _(database, mo):
    _categories = ["All categories"]
    for _row in database.execute("SELECT name FROM categories ORDER BY name"):
        _categories.append(_row[0])
    _methods = ["All methods"]
    for _row in database.execute("SELECT DISTINCT verification FROM offers ORDER BY verification"):
        _methods.append(_row[0])
    offer_search = mo.ui.text(value="", label="Search companies or offers", full_width=True)
    offer_category = mo.ui.dropdown(options=_categories, value="All categories", label="Category")
    offer_method = mo.ui.dropdown(options=_methods, value="All methods", label="Verification")
    return offer_category, offer_method, offer_search


@app.cell
def _(database, html, mo, offer_category, offer_method, offer_search, search_offers):
    matched_offers = search_offers(database, offer_search.value, offer_category.value, offer_method.value)

    def offer_link(value):
        return mo.Html(f'<a href="{html.escape(value, quote=True)}" target="_blank" rel="noopener noreferrer">View offer</a>')

    offers_table = mo.md("No offers match these filters.")
    if matched_offers:
        offers_table = mo.ui.table(matched_offers, selection=None, page_size=10,
                                  pagination=True, show_data_types=False,
                                  show_column_summaries=False,
                                  format_mapping={"Source": offer_link},
                                  wrapped_columns=["Offer", "Eligibility"])
    return matched_offers, offers_table


@app.cell(hide_code=True)
def _(GI_BILL_TOOL, RATE_LABEL, VA_SOURCE, award, children, database, dollars,
      estimated_va, expense_chart, expense_inputs, housing, income_mode,
      matched_offers, mo, monthly_totals, monthly_va, offer_category,
      offer_method, offer_search, offers_table, other_income, parents,
      rating, reference_counts, spouse):
    _award_input = mo.md("")
    if income_mode.value == "Enter my award amount":
        _award_input = award
    _expense_widgets = []
    for _widget in expense_inputs.values():
        _expense_widgets.append(_widget)
    _budget = mo.vstack([
        mo.md("## Your VA income"),
        income_mode,
        mo.hstack([rating, parents], wrap=True, justify="start"),
        mo.hstack([spouse, children], wrap=True, justify="start"),
        mo.md(f"**Basic monthly estimate: {dollars(estimated_va)}** · {RATE_LABEL}. [VA source]({VA_SOURCE})"),
        mo.md("This lookup covers ordinary basic compensation and dependent children under 18. Use your actual award amount for school-age adult children, special monthly compensation, Aid and Attendance, or other adjustments."),
        _award_input,
        mo.md(f"## GI Bill housing\n[Open VA’s GI Bill Comparison Tool]({GI_BILL_TOOL}) in a separate tab, find your school and enrollment estimate, then enter the housing amount below."),
        housing,
        mo.md("Use the amount expected for the month you are planning, including any partial month adjustment. Enter **0 during school breaks** or months when you will not receive housing. The calculator link does not automatically transfer your result."),
        other_income,
        mo.md("## Monthly expenses"),
        mo.vstack(_expense_widgets),
        mo.md("## Your monthly picture"),
        mo.hstack([
            mo.stat(dollars(monthly_totals["income_cents"]), label="Total income"),
            mo.stat(dollars(monthly_totals["expense_cents"]), label="Total expenses"),
            mo.stat(dollars(monthly_totals["remaining_cents"]), label="Remaining / shortfall"),
        ], wrap=True),
        mo.md(f"VA income included: **${monthly_va:,.2f}**. Figures are planning estimates based on the amounts you entered."),
        expense_chart,
    ], gap=1.5)
    _discounts = mo.vstack([
        mo.md("## Find military savings\nSearch a curated directory of public programs. Verify the current terms and your eligibility on the company’s site."),
        mo.md("[Browse military offers on ID.me](https://shop.id.me/military) · [Browse GOVX](https://www.govx.com/)"),
        offer_search,
        mo.hstack([offer_category, offer_method], wrap=True, justify="start"),
        mo.md(f"**{len(matched_offers)} matching offers**. Descriptions are summaries; exclusions, limits, and availability are set by the provider. The Checked column records the last public-source review."),
        offers_table,
    ], gap=1.5)
    _counts = reference_counts(database)
    _sources = mo.md(f"""
    ## Sources and scope
    - **VA compensation:** [{RATE_LABEL}]({VA_SOURCE}). Transcribed from VA's published tables; reviewed December 3, 2026.
    - **GI Bill:** [VA’s official comparison tool]({GI_BILL_TOOL}); the housing amount is entered by the user.
    - **Discounts:** {_counts['offers']} public programs, with an individual source link and review date on each listing. Verification and purchases take place on the provider's site.

    This is an independent student project. The rates and your inputs support a planning estimate; VA determines actual benefits. User-entered income and expenses are not saved, logged, sent to an AI service, or included in the reference database.
    """)
    mo.ui.tabs({"My budget": _budget, "Military discounts": _discounts,
                "Sources & scope": _sources})
    return


if __name__ == "__main__":
    app.run()
