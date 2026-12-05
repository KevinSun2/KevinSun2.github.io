"""Session-only sidebar conversation for budget entries and public discounts."""

import html
import re
from copy import deepcopy
from decimal import Decimal

from ai_guide import GuideError, detect_goals, guide_step, local_step, selected_offers
from benefits import dollars
from guide_forms import EXPENSE_NAMES, PAY_MODES, VA_MODES, merged_setup, review_rows, validate_answers
from locations import STATES, state_for_zip
from payroll import monthly_cents, salary_estimate


WELCOME = "I can estimate take-home pay, add VA benefits or expenses, and find military discounts. Where would you like to start?"
PROMPTS = {
    "pay_mode": "Should I calculate from your annual salary or use monthly take-home from a paystub? Reply salary or paystub.",
    "salary": "What is your annual gross salary, before taxes?",
    "location": "What five-digit home/work ZIP should I use for taxes? You can also enter a two-letter state code.",
    "filing": "How do you file? Reply single, married jointly (one earner), or head of household.",
    "retirement": "What percent of salary goes to your traditional 401(k)? Enter 0 if none.",
    "health": "How much do you pay per year in pretax payroll health premiums? Enter 0 if none.",
    "hsa": "How much goes into your eligible self-only HSA through payroll each year? Enter 0 if none.",
    "posttax": "What are your annual after-tax payroll deductions? Enter 0 if none.",
    "actual_pay": "How much take-home pay do you receive per month?",
    "income_mode": "Should I use your monthly VA award or estimate from a disability rating? Reply award or rating.",
    "award": "How much is your monthly VA disability award?",
    "rating": "What is your combined VA disability rating, from 0% to 100% in steps of 10?",
    "spouse": "Do you have a dependent spouse? Reply yes or no.",
    "parents": "How many dependent parents should I include? Enter 0, 1, or 2.",
    "children": "How many dependent children under 18 should I include?",
    "housing": "How much GI Bill housing do you expect this month? Enter an amount or keep to retain your current housing setting.",
    "other_income": "What other monthly take-home income should I include? Enter 0 if none.",
}


def initial_guide_state():
    return {"history": [], "section": None, "steps": [], "answers": {}, "requests": 0}


def fields(section, entries):
    if section == "pay":
        if entries.get("pay_mode") == PAY_MODES[1]:
            return ["pay_mode", "actual_pay"]
        return ["pay_mode", "salary", "location", "filing", "retirement", "health", "hsa", "posttax"]
    if section == "benefits":
        source = ["award"] if entries.get("income_mode") == VA_MODES[1] else ["rating", "spouse", "parents", "children"]
        return ["income_mode", *source, "housing", "other_income"]
    return EXPENSE_NAMES


def progress(state):
    entries = {}
    for update in state["steps"]:
        entries.update(update)
    sequence = fields(state["section"], entries)
    return entries, sequence[len(state["steps"])] if len(state["steps"]) < len(sequence) else None


def question(field):
    if field in EXPENSE_NAMES:
        return f"How much do you spend on {field.lower()} per month? Enter 0 if none."
    return PROMPTS[field]


CHOICES = {
    "pay_mode": {"salary": PAY_MODES[0], "annual salary": PAY_MODES[0], "paystub": PAY_MODES[1],
                 "actual": PAY_MODES[1], "take-home": PAY_MODES[1]},
    "income_mode": {"award": VA_MODES[1], "rating": VA_MODES[0]},
    "filing": {"single": "single", "married": "married", "married jointly": "married",
               "married filing jointly": "married", "head of household": "head"},
    "spouse": {"yes": True, "no": False},
}


def parse_answer(field, message):
    word = message.strip().casefold().rstrip(".!?").strip()
    if field in CHOICES:
        if word not in CHOICES[field]:
            raise ValueError("Choose one of the options in the question.")
        return {field: CHOICES[field][word]}
    if field == "location":
        if word.upper() in STATES:
            return {"tax_zip": "", "tax_state_override": word.upper()}
        state_for_zip(word)
        return {"tax_zip": word, "tax_state_override": ""}
    if field == "housing" and word == "keep":
        return {}
    is_percent = field in ("rating", "retirement")
    is_count = field in ("parents", "children")
    number = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]{1,2})?"
    pattern = number + r"%?" if is_percent else (r"[0-9]+" if is_count else r"\$?\s*" + number + "k?")
    if len(word) > 20 or not re.fullmatch(pattern, word):
        raise ValueError("Enter one nonnegative number in the units asked for.")
    value = Decimal(word.strip("$%k ").replace(",", "")) * (1000 if word.endswith("k") else 1)
    if is_count or field == "rating":
        choices = {"rating": range(0, 101, 10), "parents": range(3), "children": range(21)}
        if value not in choices[field]:
            raise ValueError("That value is outside the supported range.")
        return {field: int(value)}
    if is_percent and value > 100:
        raise ValueError("Enter a percentage from 0 to 100.")
    return {field: float(value)}


def match_section(message):
    if re.search(r"\b(pay|salary|wages|budget|paycheck|paystub|income|taxes)\b", message):
        return "pay"
    if re.search(r"\b(benefits?|disability|va|gi bill)\b", message):
        return "benefits"
    if re.search(r"\b(expense[s]?|costs|bills)\b", message):
        return "expenses"
    return None


def guide_actions(connection, get_state, set_state, capture_inputs, set_defaults):
    def recommend(state, goals):
        try:
            if state["requests"] >= 20:
                raise GuideError("Session request limit reached.")
            state["requests"] += 1
            plan, _ = guide_step(connection, list(state["answers"]), goals, False)
        except GuideError:
            plan, _ = local_step(connection, list(state["answers"]), goals, False)
        links = [(row["Company"], row["Source"]) for row in selected_offers(connection, plan["offer_ids"])]
        message = f"{plan['source']} · {', '.join(goals)}. Check eligibility and current terms with each program."
        return message, links

    def respond(state, message):
        goals = detect_goals(re.sub(r"take[- ]home", "takehome", message, flags=re.I))
        if goals:
            reply, links = recommend(state, goals)
            if state["section"]:
                reply += "\n" + question(progress(state)[1])
            return reply, links
        section = state["section"]
        if section is None:
            section = match_section(message.casefold())
            if section is None:
                return "Try “estimate my pay”, “VA benefits”, “expenses”, or a spending need like sneakers or a vacation.", []
            state["answers"].pop(section, None)
            state.update(section=section, steps=[])
            return question(progress(state)[1]), []
        if message.casefold() == "back":
            if state["steps"]:
                state["steps"].pop()
            return question(progress(state)[1]), []
        _, field = progress(state)
        try:
            update = parse_answer(field, message)
        except ValueError as error:
            return f"{error}\n{question(field)}", []
        state["steps"].append(update)
        entries, next_field = progress(state)
        if next_field:
            return question(next_field), []
        error = validate_answers(section, entries)
        if error:
            state["steps"].pop()
            return f"{error} Type back to revise an earlier answer.\n{question(field)}", []
        state["answers"][section] = entries
        state.update(section=None, steps=[])
        reply = "Your entries are ready below. Review and apply them, or start another section."
        if section == "pay" and entries["pay_mode"] == PAY_MODES[0]:
            location = state_for_zip(entries["tax_zip"], entries["tax_state_override"])
            estimate = salary_estimate(entries["salary"], entries["filing"], entries["retirement"],
                                       entries["health"], entries["hsa"], entries["posttax"], state_code=location)
            reply = f"Estimated monthly take-home is {dollars(monthly_cents(estimate['net_cents']))}. " + reply
        return reply, []

    def send(value):
        if not isinstance(value, str) or not value.strip():
            return
        state = deepcopy(get_state())
        message = value.strip()
        reply, links = respond(state, message)
        state["history"].extend([("You", message, []), ("Assistant", reply, links)])
        set_state(state)

    def apply(_=None):
        state = deepcopy(get_state())
        if state["answers"]:
            set_defaults(merged_setup(capture_inputs(), state["answers"]))
            state["answers"] = {}
            state["history"].append(("Assistant", "Applied your reviewed entries. Your totals are in Budget.", []))
            set_state(state)

    def reset(_=None):
        state = initial_guide_state()
        state["requests"] = get_state()["requests"]
        set_state(state)

    return {"send": send, "apply": apply, "reset": reset}


def guide_panel(mo, state, actions):
    bubbles = []
    for role, message, links in [("Assistant", WELCOME, []), *state["history"]]:
        body = html.escape(message).replace("\n", "<br>")
        for title, url in links:
            body += f'<br><a href="{html.escape(url, quote=True)}" target="_blank" rel="noopener noreferrer">{html.escape(title)}</a>'
        margin = "margin-left:1.6rem" if role == "You" else "margin-right:1.4rem"
        bubbles.append(f'<div style="{margin};border-inline-start:3px solid var(--border);padding:0.25rem 0.65rem;margin-block:0.55rem;overflow-wrap:anywhere"><small><strong>{role}</strong></small><div>{body}</div></div>')
    transcript = mo.Html('<div role="log" aria-label="Budget conversation" style="display:flex;flex-direction:column-reverse;max-height:45vh;overflow:auto"><div>' + "".join(bubbles) + '</div></div>')
    composer = mo.ui.text(label="Message", placeholder="Ask about pay, benefits or discounts", max_length=500, full_width=True).form(
        submit_button_label="Send", clear_on_submit=True, on_change=actions["send"])
    parts = [mo.md("## Budget assistant"), transcript, composer]
    if state["section"]:
        parts.append(mo.md("Type **back** to revise your previous answer."))
    rows = review_rows(state["answers"])
    apply_button = None
    if rows:
        review = "".join(f'<li>{html.escape(row["Field"])}: <strong>{html.escape(row["Your confirmed entry"])}</strong></li>' for row in rows)
        parts.append(mo.Html('<p><strong>Review budget entries</strong></p><ul>' + review + '</ul>'))
        apply_button = mo.ui.button(label="Apply to my budget", kind="success", on_click=actions["apply"])
        parts.append(apply_button)
    if state["history"]:
        parts.append(mo.ui.button(label="Clear chat and draft", on_click=actions["reset"]))
    return mo.sidebar(parts, width="min(24rem, 90vw)"), {"composer": composer, "apply_button": apply_button}

