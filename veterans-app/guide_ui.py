"""Guided questions, local financial answers, review, and sourced offer links."""

import html

from ai_guide import GOALS, GuideError, detect_goals, guide_step, local_step, selected_offers
from guide_forms import (PAY_MODES, answer_widgets, batch_fields, merged_setup,
                         review_rows, validate_answers, validate_frontend_answers)
from benefits import dollars
from locations import state_for_zip
from payroll import monthly_cents, salary_estimate


def initial_guide_state():
    return {"answers": {}, "goals": [], "guided": True, "plan": None,
            "error": "", "requests": 0, "applied": False, "pay_mode": None}


def guide_actions(connection, get_state, set_state, capture_inputs, set_defaults):
    def refresh(state):
        state["error"] = ""
        if state["requests"] >= 20:
            state["error"] = "The AI request limit for this session was reached. The local guide is available."
            state["plan"], _ = local_step(connection, state["answers"], state["goals"], state["guided"])
        else:
            state["requests"] += 1
            try:
                state["plan"], _ = guide_step(connection, state["answers"], state["goals"], state["guided"])
            except GuideError as error:
                state["error"] = str(error)
                state["plan"], _ = local_step(connection, state["answers"], state["goals"], state["guided"])
        set_state(state)

    def start(value):
        if value is None:
            return
        state = dict(get_state())
        state["goals"] = detect_goals(value["request"], value["goals"])
        state["guided"] = bool(value["guided"])
        refresh(state)

    def answer(section, value):
        if value is None:
            return
        state = dict(get_state())
        error = validate_answers(section, value)
        if error:
            state["error"] = error
            set_state(state)
            return
        answers = dict(state["answers"])
        answers[section] = dict(value)
        state["answers"] = answers
        state["applied"] = False
        refresh(state)

    def apply(_=None):
        state = dict(get_state())
        if not state["answers"]:
            return
        try:
            updated = merged_setup(capture_inputs(), state["answers"])
        except ValueError as error:
            state["error"] = str(error)
            set_state(state)
            return
        set_defaults(updated)
        state["applied"] = True
        set_state(state)

    def restart(_=None):
        state = initial_guide_state()
        state["requests"] = get_state()["requests"]
        set_state(state)

    def select_pay_mode(value):
        if value not in PAY_MODES:
            return
        state = dict(get_state())
        state["pay_mode"] = value
        state["error"] = ""
        set_state(state)

    return {"start": start, "answer": answer, "apply": apply, "restart": restart,
            "select_pay_mode": select_pay_mode}


def guide_panel(mo, connection, state, actions, current):
    start_form = batch_fields(mo, {
        "request": mo.ui.text(value="", full_width=True, label="What are you planning?",
                               placeholder="For example: a vacation and new sneakers"),
        "goals": mo.ui.multiselect(options=list(GOALS), value=state["goals"], label="Spending categories (optional)"),
        "guided": mo.ui.checkbox(value=state["guided"], label="Also guide me through my budget"),
    }).form(submit_button_label="Start / update my guide", on_change=actions["start"])
    parts = [
        mo.md("## AI setup & savings guide\nTell me what you are planning, then answer a few questions about your budget. I can prepare entries for you to review and find relevant public military discount programs. You can also turn off budget questions and browse savings only."),
        mo.md("Your shopping text is interpreted locally into the categories shown below. Only those category labels, completed-section names, and public program descriptions go to OpenRouter. Your financial answers, ZIP, and original text stay here. Confirm zero for amounts that do not apply; I will not invent amounts for you."),
        start_form,
    ]
    controls = {"start_form": start_form, "answer_form": None, "apply_button": None, "pay_mode": None}
    if state["plan"] is None:
        return mo.vstack(parts, gap=1.5), controls
    plan = state["plan"]
    parts.append(mo.md("**Spending needs:** " + (", ".join(state["goals"]) or "Budget setup only")))
    if state["error"]:
        parts.append(mo.callout(mo.Html(html.escape(state["error"])), kind="warn"))
    parts.append(mo.md("**" + plan["source"] + "**"))
    parts.append(mo.Html("<p>" + html.escape(plan["question"]) + "</p>"))
    section = plan["next_section"]
    if section != "done":
        defaults = dict(current)
        if section in state["answers"]:
            if section == "expenses":
                defaults["expenses"] = state["answers"][section]
            else:
                defaults.update(state["answers"][section])
        pay_mode = None
        if section == "pay":
            pay_mode = state.get("pay_mode") or defaults.get("pay_mode", PAY_MODES[0])
            defaults["pay_mode"] = pay_mode
            mode_control = mo.ui.dropdown(options=PAY_MODES, value=pay_mode, label="Pay source",
                                           on_change=actions["select_pay_mode"])
            controls["pay_mode"] = mode_control
            parts.append(mode_control)
            if pay_mode == PAY_MODES[0]:
                parts.append(mo.md("Enter gross salary and deductions below. The app calculates taxes and take-home pay; no take-home amount is required."))
        fields = answer_widgets(mo, section, defaults)

        def submit_answers(value):
            if value is None:
                return
            confirmed = dict(value)
            if section == "pay":
                confirmed["pay_mode"] = pay_mode
            actions["answer"](section, confirmed)

        answer_form = batch_fields(mo, fields).form(
            submit_button_label="Confirm these entries & continue",
            validate=lambda value: validate_frontend_answers(section, value, pay_mode),
            on_change=submit_answers,
        )
        controls["answer_form"] = answer_form
        if section == "benefits":
            parts.append(mo.md("Housing here uses the actual/expected payment for the month. Use the VA ZIP lookup in **Income & benefits** if you need an estimate; you can change the housing source there after applying this draft."))
        if section == "expenses":
            parts.append(mo.md("These are monthly costs. Your existing additional expense rows will be kept; add more in **Expenses** whenever you need them."))
        parts.append(answer_form)
    rows = review_rows(state["answers"])
    if rows:
        pay = state["answers"].get("pay")
        if pay and pay["pay_mode"] == PAY_MODES[0]:
            tax_state = state_for_zip(pay["tax_zip"], pay["tax_state_override"]) if pay["salary"] else None
            estimate = salary_estimate(pay["salary"], pay["filing"], pay["retirement"], pay["health"],
                                       pay["hsa"], pay["posttax"], state_code=tax_state)
            parts.append(mo.stat(dollars(monthly_cents(estimate["net_cents"])), label="Calculated monthly take-home estimate"))
        parts.append(mo.md("### Review your confirmed entries\nApplying changes the matching budget fields. Other manual inputs and custom expenses are kept."))
        parts.append(mo.ui.table(rows, selection=None, pagination=False, show_column_summaries=False))
        apply_button = mo.ui.button(label="Apply reviewed entries to my budget", kind="success", on_click=actions["apply"])
        controls["apply_button"] = apply_button
        parts.append(apply_button)
    if state["applied"]:
        parts.append(mo.callout(mo.md("Your reviewed entries are now in **Income & benefits** and **Expenses**. Open **Budget** to see the result. You can edit any field afterward."), kind="success"))
    offers = selected_offers(connection, plan["offer_ids"])
    if state["goals"]:
        parts.append(mo.md("### Programs for your spending needs\nThese are sourced program links, not live prices or guaranteed savings. Check current terms, eligibility, and the final total on the provider's site."))
        if not offers:
            parts.append(mo.md("No matching program is loaded for these categories. Try another category or browse the Military discounts tab."))
        for offer in offers:
            title = html.escape(offer["Company"])
            url = html.escape(offer["Source"], quote=True)
            parts.append(mo.Html(
                '<div style="border:1px solid #ccd8d3;border-radius:8px;padding:12px">'
                f'<strong><a href="{url}" target="_blank" rel="noopener noreferrer">{title}</a></strong>'
                f'<p>{html.escape(offer["Offer"])}</p>'
                f'<p>Eligibility: {html.escape(offer["Eligibility"])}</p>'
                f'<small>Verification: {html.escape(offer["Verification"])} | Reviewed {html.escape(offer["Checked"])}</small></div>'
            ))
    parts.append(mo.ui.button(label="Clear guide draft", on_click=actions["restart"]))
    return mo.vstack(parts, gap=1.5), controls
