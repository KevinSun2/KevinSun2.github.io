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
                          reference_counts, search_offers, to_cents)
    from housing import HOUSING_SOURCE, fetch_housing_reference, housing_cents
    from payroll import FILING_STATUSES, TAX_RULES, monthly_cents, salary_estimate
    from expenses import add_expense, combine_expenses, expense_error, remove_expense
    from locations import STATE_DATA, STATE_OPTIONS, ZIP_SOURCE, state_for_zip
    from guide_forms import batch_fields, choice_label
    from guide_ui import guide_actions, guide_panel, initial_guide_state
    return (FILING_STATUSES, GI_BILL_TOOL, HOUSING_SOURCE, RATE_LABEL, TAX_RULES,
            VA_SOURCE, alt, budget_totals, compensation_cents, dollars,
            fetch_housing_reference, housing_cents, html, mo, monthly_cents,
            open_database, pl, reference_counts, salary_estimate, search_offers, to_cents,
            add_expense, combine_expenses, expense_error, remove_expense,
            STATE_DATA, STATE_OPTIONS, ZIP_SOURCE, state_for_zip,
            batch_fields, choice_label, guide_actions, guide_panel, initial_guide_state)


@app.cell
def _(open_database):
    database = open_database()
    return (database,)


@app.cell(hide_code=True)
def _(mo):
    mo.md("""
    # Veteran Benefits & Savings
    Bring salary, taxes, VA compensation, GI Bill housing, and living costs
    into one monthly plan. Your financial entries stay in this session.
    """)
    return


@app.cell
def _(mo):
    get_setup_defaults, set_setup_defaults = mo.state({}, allow_self_loops=True)
    return get_setup_defaults, set_setup_defaults


@app.cell
def _(initial_guide_state, mo):
    get_guide_state, set_guide_state = mo.state(initial_guide_state(), allow_self_loops=True)
    return get_guide_state, set_guide_state


@app.cell
def _(mo):
    get_active_tab, set_active_tab = mo.state("AI guide", allow_self_loops=True)
    return get_active_tab, set_active_tab


@app.cell
def _(STATE_OPTIONS, choice_label, get_setup_defaults, mo):
    _seed = get_setup_defaults()
    tax_zip = mo.ui.text(value=_seed.get("tax_zip", ""), label="Home/work ZIP for taxes", placeholder="Five digits, e.g., 02457")
    tax_state_override = mo.ui.dropdown(options=STATE_OPTIONS, value=choice_label(STATE_OPTIONS, _seed.get("tax_state_override", ""), "Use ZIP result"), label="State override (optional)")
    return tax_state_override, tax_zip


@app.cell
def _(STATE_DATA, state_for_zip, tax_state_override, tax_zip):
    tax_state = None
    tax_location_message = ""
    try:
        tax_state = state_for_zip(tax_zip.value, tax_state_override.value)
        tax_location_message = "Tax state: " + STATE_DATA["states"][tax_state]["name"]
        if tax_state_override.value:
            tax_location_message += " (selected override)"
    except ValueError as _error:
        tax_location_message = str(_error)
    return tax_location_message, tax_state


@app.cell
def _(FILING_STATUSES, choice_label, get_setup_defaults, mo):
    _seed = get_setup_defaults()
    pay_mode = mo.ui.dropdown(options=["Calculate from annual salary", "Enter actual take-home pay"],
                              value=_seed.get("pay_mode", "Calculate from annual salary"), label="Pay source for budget")
    salary = mo.ui.number(start=0, step=100, value=_seed.get("salary", 0), label="Annual gross salary ($)")
    filing = mo.ui.dropdown(options=FILING_STATUSES, value=choice_label(FILING_STATUSES, _seed.get("filing", "single"), "Single"), label="Tax filing status")
    retirement = mo.ui.number(start=0, stop=100, step=0.1, value=_seed.get("retirement", 0), label="Traditional pretax 401(k) (%)")
    health = mo.ui.number(start=0, step=1, value=_seed.get("health", 0), label="Annual pretax payroll health premiums ($)")
    hsa = mo.ui.number(start=0, step=1, value=_seed.get("hsa", 0), label="Annual self-only HSA through payroll ($)")
    posttax = mo.ui.number(start=0, step=1, value=_seed.get("posttax", 0), label="Annual after-tax payroll deductions ($)")
    actual_pay = mo.ui.number(start=0, step=0.01, value=_seed.get("actual_pay", 0), label="Actual monthly take-home pay ($)")
    return actual_pay, filing, health, hsa, pay_mode, posttax, retirement, salary


@app.cell
def _(actual_pay, filing, health, hsa, monthly_cents, pay_mode, posttax,
      retirement, salary, salary_estimate, tax_state, to_cents):
    payroll = None
    pay_error = ""
    try:
        payroll = salary_estimate(salary.value or 0, filing.value, retirement.value or 0,
                                  health.value or 0, hsa.value or 0, posttax.value or 0,
                                  state_code=tax_state)
    except ValueError as _error:
        pay_error = str(_error)
    salary_income_cents = None if payroll is None else monthly_cents(payroll["net_cents"])
    if pay_mode.value == "Enter actual take-home pay":
        salary_income_cents = to_cents(actual_pay.value or 0)
    return pay_error, payroll, salary_income_cents


@app.cell
def _(dollars, mo, monthly_cents, pay_error, payroll):
    payroll_summary = mo.callout(mo.md(pay_error), kind="warn") if pay_error else mo.md("")
    if payroll is not None:
        _labels = {"gross_cents": "Gross salary", "retirement_cents": "Traditional 401(k)",
                   "health_cents": "Pretax health premiums", "hsa_cents": "Payroll HSA",
                   "federal_cents": "Federal income tax", "state_cents": payroll["state_name"] + " base income-tax estimate",
                   "social_cents": "Social Security", "medicare_cents": "Medicare",
                   "posttax_cents": "After-tax payroll deductions", "net_cents": "Take-home pay"}
        _rows = [{"Item": _label, "Annual": dollars(payroll[_key]),
                  "Monthly average": dollars(monthly_cents(payroll[_key]))}
                 for _key, _label in _labels.items()]
        payroll_summary = mo.vstack([
            mo.hstack([mo.stat(dollars(monthly_cents(payroll["net_cents"])), label="Monthly base take-home estimate"),
                       mo.stat(dollars(payroll["taxes_cents"]), label="Annual taxes"),
                       mo.stat(dollars(payroll["pretax_cents"]), label="Annual pretax deductions")], wrap=True),
            mo.ui.table(_rows, selection=None, pagination=False, show_column_summaries=False),
            mo.md(f"Federal taxable income: **{dollars(payroll['federal_taxable_cents'])}**. State taxable base: **{dollars(payroll['state_taxable_cents'])}**. State table year: **{payroll['state_year'] or 'select a ZIP'}**. Monthly rows are rounded separately."),
            mo.callout(mo.md(" ".join(payroll["state_notes"])), kind="info") if payroll["state_notes"] else mo.md(""),
        ])
    return (payroll_summary,)


@app.cell
def _(batch_fields, get_setup_defaults, mo):
    _seed = get_setup_defaults()
    _housing_seed = _seed.get("housing_form") or {}
    rating = mo.ui.dropdown(options=list(range(0, 101, 10)), value=_seed.get("rating", 0), label="Combined VA rating (%)")
    spouse = mo.ui.checkbox(value=_seed.get("spouse", False), label="Dependent spouse")
    parents = mo.ui.dropdown(options=[0, 1, 2], value=_seed.get("parents", 0), label="Dependent parents")
    children = mo.ui.number(start=0, stop=20, step=1, value=_seed.get("children", 0), label="Dependent children under 18")
    income_mode = mo.ui.dropdown(options=["Estimate from rating", "Enter my award amount"], value=_seed.get("income_mode", "Estimate from rating"), label="VA income source")
    award = mo.ui.number(start=0, step=0.01, value=_seed.get("award", 0), label="Actual monthly VA award ($)")
    housing_mode = mo.ui.dropdown(options=["Enter actual payment", "Look up VA housing rate"], value=_seed.get("housing_mode", "Enter actual payment"), label="GI Bill housing source")
    housing = mo.ui.number(start=0, step=0.01, value=_seed.get("housing", 0), label="Actual GI Bill housing payment for this month ($)")
    housing_form = batch_fields(mo, {
        "zip": mo.ui.text(value=_housing_seed.get("zip", ""), label="School / training campus ZIP (five digits)"),
        "online": mo.ui.checkbox(value=_housing_seed.get("online", False), label="Online-only courses (ZIP not needed)"),
        "eligibility": mo.ui.dropdown(options=[50, 60, 70, 80, 90, 100], value=_housing_seed.get("eligibility", 100), label="GI Bill eligibility tier (%)"),
        "pursuit": mo.ui.number(start=0, stop=100, step=0.1, value=_housing_seed.get("pursuit", 100), label="Unrounded rate of pursuit (%)"),
        "days": mo.ui.number(start=0, stop=30, step=1, value=_housing_seed.get("days", 0), label="Payable days (VA 30-day month; 0 for a break)"),
        "eligible": mo.ui.checkbox(value=_housing_seed.get("eligible", False), label="I am an eligible Chapter 33 veteran, off active duty; first used benefits on/after Jan. 1, 2018"),
    }).form(submit_button_label="Get VA housing rate", clear_on_submit=False)
    other_income = mo.ui.number(start=0, step=0.01, value=_seed.get("other_income", 0), label="Additional monthly take-home income, excluding pay above ($)")
    return (award, children, housing, housing_form, housing_mode,
            income_mode, other_income, parents, rating, spouse)


@app.cell
def _(get_setup_defaults, mo):
    _seed = get_setup_defaults().get("expenses", {})
    expense_inputs = {}
    for _category in ["Housing", "Utilities", "Food", "Transportation", "Insurance"]:
        expense_inputs[_category] = mo.ui.number(start=0, step=0.01, value=_seed.get(_category, 0), label=f"{_category} ($)")
    return (expense_inputs,)


@app.cell
def _(mo):
    get_custom_expenses, set_custom_expenses = mo.state([], allow_self_loops=True)
    return get_custom_expenses, set_custom_expenses


@app.cell
def _(add_expense, batch_fields, expense_error, mo, remove_expense, set_custom_expenses):
    def save_custom_expense(value):
        if value is not None:
            set_custom_expenses(lambda rows: add_expense(rows, value["name"], value["amount"]))

    def delete_custom_expense(expense_id):
        set_custom_expenses(lambda rows: remove_expense(rows, expense_id))

    custom_expense_form = batch_fields(mo, {
        "name": mo.ui.text(value="", label="Expense name", placeholder="e.g., Pet care or Gym membership", full_width=True),
        "amount": mo.ui.number(start=0, step=0.01, value=0, label="Monthly amount ($)"),
    }).form(submit_button_label="Add additional expense", clear_on_submit=True,
            validate=expense_error, on_change=save_custom_expense)
    return custom_expense_form, delete_custom_expense, save_custom_expense


@app.cell
def _(delete_custom_expense, dollars, get_custom_expenses, html, mo):
    _rows = []
    for _expense in get_custom_expenses():
        _remove = mo.ui.button(label="Remove", kind="neutral",
                               on_click=lambda _, expense_id=_expense["id"]: delete_custom_expense(expense_id))
        _rows.append(mo.hstack([
            mo.Html(f"<span>{html.escape(_expense['name'])}</span>"),
            mo.md(dollars(_expense["amount_cents"])), _remove,
        ], wrap=True, justify="space-between"))
    custom_expense_list = mo.vstack(_rows) if _rows else mo.md("No additional expenses yet. Add a name and monthly amount below.")
    return (custom_expense_list,)


@app.cell
def _(combine_expenses, expense_inputs, get_custom_expenses):
    monthly_expenses = combine_expenses(
        {_name: _widget.value or 0 for _name, _widget in expense_inputs.items()},
        get_custom_expenses(),
    )
    return (monthly_expenses,)


@app.cell
def _(dollars, fetch_housing_reference, get_setup_defaults, housing, housing_cents, housing_form, housing_mode, mo, to_cents):
    housing_amount_cents = to_cents(housing.value or 0)
    housing_status = mo.md("")
    if housing_mode.value == "Look up VA housing rate":
        housing_amount_cents = None
        housing_status = mo.callout(mo.md("Complete the housing form and submit it to include housing in your budget."), kind="info")
        _submitted = housing_form.value or get_setup_defaults().get("housing_form")
        if _submitted is not None:
            _form = _submitted
            try:
                if not _form["eligible"] or _form["pursuit"] <= 50 or not _form["days"]:
                    housing_amount_cents = 0
                    housing_status = mo.md("**Housing included: $0.00.** Eligibility confirmation, enrollment above half time, and payable days are required.")
                else:
                    _reference = fetch_housing_reference(_form["zip"], _form["online"])
                    housing_amount_cents = housing_cents(_reference["base_cents"], _form["eligibility"], _form["pursuit"], int(_form["days"]), _form["eligible"])
                    housing_status = mo.md(f"**Housing included: {dollars(housing_amount_cents)}**. {_reference['area']}; full-month base **{dollars(_reference['base_cents'])}**. VA data year **{_reference['year']}** (Aug. 1, {_reference['year']} to July 31, {_reference['year'] + 1}). Data published {_reference['data_published'][:10]}; retrieved {_reference['retrieved_at'][:10]}. Adjusted for eligibility, pursuit, and payable days.")
            except ValueError as _error:
                housing_status = mo.callout(mo.md(str(_error) + " Budget totals are paused until a rate is available or you switch to actual payment."), kind="warn")
    return housing_amount_cents, housing_status


@app.cell
def _(award, budget_totals, children, compensation_cents, database,
      housing_amount_cents, income_mode, monthly_expenses, other_income, parents, rating,
      salary_income_cents, spouse):
    estimated_va = compensation_cents(database, rating.value, spouse.value, parents.value, int(children.value or 0))
    monthly_va = estimated_va / 100
    if income_mode.value == "Enter my award amount":
        monthly_va = award.value or 0
    monthly_totals = None
    if housing_amount_cents is not None and salary_income_cents is not None:
        monthly_totals = budget_totals(monthly_va, housing_amount_cents / 100,
                                       salary_income_cents / 100 + (other_income.value or 0), monthly_expenses)
    return estimated_va, monthly_totals, monthly_va


@app.cell
def _(alt, monthly_expenses, pl):
    _rows = [{"Category": _name, "Monthly expense": _amount} for _name, _amount in monthly_expenses.items()]
    expense_chart = alt.Chart(pl.DataFrame(_rows)).mark_bar(color="#18665c").encode(
        x=alt.X("Monthly expense:Q", title="Monthly living expenses ($)"),
        y=alt.Y("Category:N", sort="-x", title=None),
        tooltip=["Category:N", alt.Tooltip("Monthly expense:Q", format="$,.2f")],
    ).properties(height=250)
    return (expense_chart,)


@app.cell
def _(database, mo):
    _categories = ["All categories"] + [_row[0] for _row in database.execute("SELECT name FROM categories ORDER BY name")]
    _methods = ["All methods"] + [_row[0] for _row in database.execute("SELECT DISTINCT verification FROM offers ORDER BY verification")]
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


@app.cell
def _(actual_pay, award, children, expense_inputs, filing, get_setup_defaults,
      health, housing, housing_amount_cents, housing_form, housing_mode, hsa,
      income_mode, other_income, parents, pay_mode, posttax, rating, retirement,
      salary, spouse, tax_state_override, tax_zip):
    def capture_setup_inputs():
        widgets = {"actual_pay": actual_pay, "award": award, "children": children,
                   "filing": filing, "health": health, "housing": housing,
                   "housing_mode": housing_mode, "hsa": hsa, "income_mode": income_mode,
                   "other_income": other_income, "parents": parents, "pay_mode": pay_mode,
                   "posttax": posttax, "rating": rating, "retirement": retirement,
                   "salary": salary, "spouse": spouse, "tax_state_override": tax_state_override,
                   "tax_zip": tax_zip}
        current = {}
        for name, widget in widgets.items():
            current[name] = widget.value
        current["expenses"] = {}
        for name, widget in expense_inputs.items():
            current["expenses"][name] = widget.value or 0
        current["housing_form"] = housing_form.value or get_setup_defaults().get("housing_form")
        if housing_mode.value == "Look up VA housing rate" and housing_amount_cents is not None:
            current["housing"] = housing_amount_cents / 100
        return current
    return (capture_setup_inputs,)


@app.cell
def _(capture_setup_inputs, database, get_guide_state, guide_actions, set_guide_state, set_setup_defaults):
    assistant_actions = guide_actions(database, get_guide_state, set_guide_state,
                                     capture_setup_inputs, set_setup_defaults)
    return (assistant_actions,)


@app.cell
def _(assistant_actions, capture_setup_inputs, database, get_guide_state, guide_panel, mo):
    assistant_panel, guide_controls = guide_panel(mo, database, get_guide_state(),
                                                 assistant_actions, capture_setup_inputs())
    return assistant_panel, guide_controls


@app.cell(hide_code=True)
def _(GI_BILL_TOOL, HOUSING_SOURCE, RATE_LABEL, STATE_DATA, TAX_RULES, VA_SOURCE, ZIP_SOURCE, actual_pay,
      assistant_panel,
      award, children, custom_expense_form, custom_expense_list, database, dollars, estimated_va, expense_chart, expense_inputs,
      filing, health, housing, housing_amount_cents, housing_form, housing_mode,
      housing_status, hsa, income_mode, matched_offers, mo, monthly_cents,
      monthly_expenses, monthly_totals, monthly_va, offer_category, offer_method, offer_search,
      offers_table, other_income, parents, pay_mode, payroll, payroll_summary,
      posttax, rating, reference_counts, retirement, salary, salary_income_cents, spouse,
      tax_location_message, tax_state_override, tax_zip, get_active_tab, set_active_tab):
    _salary_inputs = mo.vstack([
        mo.md("## Wages & taxes - 2026\nEnter your home/work ZIP to select a state. This is a full-year, same-state estimate for one W-2 earner under 50. Joint filing assumes a non-earning spouse. It uses standard deductions and basic personal exemptions where modeled, with no dependent or veteran exemptions. **State figures are simplified base estimates before credits, some income-related adjustments, local taxes, and state payroll programs.** Use actual take-home pay for paystub-based budgeting."),
        mo.hstack([tax_zip, tax_state_override], wrap=True, justify="start"),
        mo.callout(mo.md(tax_location_message), kind="info"),
        mo.md("ZIP lookup stays in the app. For a missing, new, or APO/FPO ZIP, select your tax state in the override field. If you live/work in different states or moved midyear, use actual take-home pay."),
        mo.hstack([salary, filing], wrap=True, justify="start"), retirement,
        mo.md("Traditional 401(k) reduces federal income taxes; state treatment can differ. It does not reduce Social Security or Medicare. Roth contributions belong in after-tax deductions."),
        health, hsa, posttax,
        mo.md("Health and HSA entries must be eligible pretax payroll deductions. HSA assumes full-year self-only eligibility and no employer or outside contributions. Leave HSA at zero if ineligible. These amounts are **annual**; avoid counting the same deductions again under living expenses."),
        payroll_summary,
        mo.md("The budget uses the base take-home estimate unless you select actual pay. Federal/state estimates are averaged over 12 months. Actual withholding and final tax can differ because of credits, phase-outs, other income, local taxes, state payroll programs, and employer Medicare withholding. Tables target **2026**, with an older state table year shown when applicable; this is not a 2027 projection. State table attribution: [paysums.com](https://paysums.com/open-data/), CC BY 4.0, adapted with documented official-source corrections."),
    ], gap=1.5)
    if pay_mode.value == "Enter actual take-home pay":
        _salary_inputs = mo.vstack([
            mo.md("## Use your paystub\nEnter the monthly take-home amount you already know. Choose **Calculate from annual salary** to have the app calculate it instead."),
            actual_pay,
        ], gap=1.5)
    _salary_tab = mo.vstack([pay_mode, _salary_inputs], gap=1.5)
    _picture = mo.callout(mo.md("Budget incomplete. Resolve salary inputs or the housing lookup, or choose actual payments."), kind="warn")
    if monthly_totals is not None:
        _picture_items = [mo.hstack([
            mo.stat(dollars(monthly_totals["income_cents"]), label="Monthly spendable income"),
            mo.stat(dollars(monthly_totals["expense_cents"]), label="Monthly living costs"),
            mo.stat(dollars(monthly_totals["remaining_cents"]), label="Remaining / shortfall"),
        ], wrap=True), mo.md(f"Pay **{dollars(salary_income_cents)}** + VA **{dollars(round(monthly_va * 100))}** + GI Bill housing **{dollars(housing_amount_cents)}** + additional income **{dollars(round((other_income.value or 0) * 100))}**. VA compensation and GI Bill housing stay outside taxable salary.")]
        if pay_mode.value == "Calculate from annual salary" and payroll is not None:
            _allocated = monthly_cents(payroll["pretax_cents"] + payroll["taxes_cents"] + payroll["posttax_cents"]) + monthly_totals["expense_cents"]
            _picture_items.append(mo.md(f"Monthly taxes: **{dollars(monthly_cents(payroll['taxes_cents']))}**; pretax savings/premiums: **{dollars(monthly_cents(payroll['pretax_cents']))}**; after-tax payroll deductions: **{dollars(monthly_cents(payroll['posttax_cents']))}**. **Total allocated including living costs: {dollars(_allocated)}**. Payroll items shown are already deducted from spendable income. Salary uses a simplified state estimate; local taxes and state payroll programs are excluded."))
        _picture = mo.vstack(_picture_items)
    _housing_controls = housing
    if housing_mode.value == "Look up VA housing rate":
        _housing_controls = mo.vstack([mo.md("Use the **training campus ZIP**, where you attend most classes. This supports standard Chapter 33 college housing for veterans first using benefits on/after January 1, 2018. Use actual payment for protected rates, transferred benefits, other programs, or award adjustments. Pursuit is credits divided by your school's full-time credits before rounding; VA pays housing only above 50% and rounds pursuit to the nearest tenth. Use **30 payable days for a full month**, fewer for a partial month, and **0 during breaks**."), housing_form])
    _benefits = mo.vstack([
        mo.md("## Your VA income"), income_mode,
        mo.hstack([rating, parents], wrap=True, justify="start"),
        mo.hstack([spouse, children], wrap=True, justify="start"),
        mo.md(f"**Basic monthly estimate: {dollars(estimated_va)}** — {RATE_LABEL}. [VA source]({VA_SOURCE})"),
        mo.md("Basic compensation covers children under 18. Use your actual award for school-age adult children, special monthly compensation, Aid and Attendance, or other adjustments."),
        award if income_mode.value == "Enter my award amount" else mo.md(""),
        mo.md(f"## GI Bill housing\n[VA's Comparison Tool]({GI_BILL_TOOL}) · [Housing rules]({HOUSING_SOURCE})"),
        housing_mode, _housing_controls, housing_status, other_income,
    ], gap=1.5)
    _income = mo.vstack([_salary_tab, mo.md("---"), _benefits], gap=2)
    _expense_total_cents = sum(round(_amount * 100) for _amount in monthly_expenses.values())
    _expenses = mo.vstack([
        mo.md("## Monthly expenses\nKeep living costs here. Include rent or your full mortgage payment under Housing. Add named expenses for loan payments, subscriptions, pet care, or anything else. Payroll deductions are already removed from take-home pay."),
        mo.stat(dollars(_expense_total_cents), label="Total monthly expenses"),
        mo.vstack(list(expense_inputs.values())),
        mo.md("### Your additional expenses"), custom_expense_list,
        custom_expense_form,
        mo.md("Add as many named expenses as you need. Remove a row to stop including it. Entries stay in this session; the budget and chart update automatically. Repeated names are combined in the chart, and every row still counts."),
        expense_chart,
    ], gap=1.5)
    _budget = mo.vstack([
        mo.md("## Your monthly picture"), _picture,
        mo.md("Use **Income & benefits** for wages, taxes, VA compensation, and GI Bill housing. Use **Expenses** for your monthly costs and personalized expense rows."),
        expense_chart,
    ], gap=1.5)
    _discounts = mo.vstack([
        mo.md("## Find military savings\nSearch public summaries; verify current terms and eligibility on the provider's site."),
        mo.md("[ID.me military offers](https://shop.id.me/military) · [GOVX](https://www.govx.com/)"),
        offer_search, mo.hstack([offer_category, offer_method], wrap=True, justify="start"),
        mo.md(f"**{len(matched_offers)} matching offers**. Checked records the last public-source review."), offers_table,
    ], gap=1.5)
    _tax_links = "\n".join(f"- [{_name}]({_url})" for _name, _url in TAX_RULES["sources"].items())
    _sources = mo.md(f"""
    ## Sources and scope
    - **VA compensation:** [{RATE_LABEL}]({VA_SOURCE}). Published reference snapshot, reviewed December 3, 2026; not automatically refreshed.
    - **GI Bill:** VA's public GI Bill Comparison Tool data service supplies ZIP rates and national averages on form submission. Results show their data year and retrieval date. Failed lookups pause budget totals; actual-payment entry remains available.
    - **Taxes:** Public federal/state reference rules reviewed {TAX_RULES['reviewed_on']}, adapted from our earlier take-home-pay calculator. Bundled base-estimate rules, not a live tax-record connection. State compilation: [paysums.com, 2026 tax tables](https://paysums.com/open-data/) (CC BY 4.0), with corrections and limitations in the project guide. State table year is shown with each estimate. Credits, local taxes, state payroll programs, and some phase-outs/adjustments are excluded.
    - **Tax ZIP lookup:** [GeoNames postal data](https://www.geonames.org/export/zip/) (CC BY 3.0), adapted to {ZIP_SOURCE["zip_codes"]:,} ZIP/state mappings and bundled locally. ZIPs select the state, not local tax jurisdiction. No tax ZIP or salary is sent to an outside service.
    - **Discounts:** {reference_counts(database)['offers']} public summaries with source links and review dates.
    - **AI guide:** OpenRouter chooses a question section and ranks IDs from the public discount catalog. Only spending-category labels, completion labels, and public program text are sent. Financial answers and the original shopping text stay in this session. Every recommended link comes back from SQL, not from model-generated URLs. If AI is unavailable, the app labels the local guide clearly.

    {_tax_links}

    Financial inputs are processed for this session without saving them to disk or sending them to an AI or tax API. The training ZIP is sent to VA when you submit the lookup. No VA account information is imported. VA determines actual benefits.

    Planned next: mortgage payment breakdown, amortization, extra payments, and other loan balances.
    """)
    app_tabs = mo.ui.tabs({"AI guide": assistant_panel, "Budget": _budget, "Income & benefits": _income, "Expenses": _expenses,
                "Military discounts": _discounts, "Sources & scope": _sources},
                value=get_active_tab(), on_change=set_active_tab)
    app_tabs
    return (app_tabs,)


if __name__ == "__main__":
    app.run()
