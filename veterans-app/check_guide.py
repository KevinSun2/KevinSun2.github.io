"""Offline guide/privacy checks; --live also makes one public-data AI request."""

import json
import runpy
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from ai_guide import (GuideError, build_request, cover_spending_goals, detect_goals, guide_step,
                      offer_candidates, selected_offers, validate_reply)
from benefits import open_database
from configure_ai import configure
from guide_forms import merged_setup, validate_answers, validate_frontend_answers

database = open_database()
assert detect_goals("I am planning a vacation and new sneakers") == ["Travel", "Footwear"]
assert detect_goals("private salary 991234 and tax ZIP 22923", ["Travel"]) == ["Travel"]
candidates = offer_candidates(database, ["Travel", "Footwear"])
covered = selected_offers(database, cover_spending_goals(["Travel", "Footwear"], candidates, [candidates[0]["offer_id"]]))
assert {row["Category"] for row in covered} == {"Travel", "Clothing & footwear"}
assert len(offer_candidates(database, ["Travel"])) == 3
assert offer_candidates(database, ["' OR 1=1 --"]) == []
private = {"pay": {"salary": 991234, "tax_zip": "22923", "health": 7777}}
payload = build_request(private, ["Travel", "Footwear"], candidates, model="fixture/model")
encoded = json.dumps(payload)
for secret in ("991234", "22923", "7777", "API_KEY", "sk-or-"):
    assert secret not in payload["messages"][1]["content"]
assert payload == build_request({"pay": {"salary": 123}}, ["Travel", "Footwear"], candidates, model="fixture/model")
assert payload["provider"]["data_collection"] == "deny"
good = {"next_section": "benefits", "question": "Which VA benefits should we include?",
        "offer_ids": [candidates[0]["offer_id"]]}
assert validate_reply(good, payload, candidates)["source"] == "AI guide"
for bad in ({**good, "next_section": "pay"}, {**good, "offer_ids": [999999]},
            {**good, "question": "Go to https://fake.example"}, {**good, "offer_ids": [True]},
            {**good, "salary": 10000}):
    try:
        validate_reply(bad, payload, candidates)
    except GuideError:
        continue
    raise AssertionError("Unvalidated AI output was accepted.")
assert selected_offers(database, [candidates[0]["offer_id"]])[0]["Source"] == candidates[0]["Source"]
print("AI boundary: no financial values/ZIP/raw text in requests; malformed decisions and invented IDs/URLs rejected; links resolved by SQL. PASS.")

with TemporaryDirectory() as temporary:
    folder = Path(temporary)
    (folder / ".gitignore").write_text(".env\n", encoding="utf-8")
    source = folder / "course.env"
    source.write_text("OPENROUTER_API_KEY=fixture-key\nATIC_PASSWORD=fixture-database-secret\n", encoding="utf-8")
    configure(source, folder)
    saved = (folder / ".env").read_text(encoding="utf-8")
    assert "fixture-key" in saved and "ATIC_PASSWORD" not in saved
    assert "already" in configure(source, folder)
    (folder / ".gitignore").write_text("", encoding="utf-8")
    try:
        configure(source, folder)
    except ValueError:
        pass
    else:
        raise AssertionError("Key setup ran without .env ignore protection.")
print("Key setup: ignore guard, key-only copying, and existing-key preservation PASS.")

sent = []


def submit_form(form, frontend):
    # Exercise the same validation RPC the browser calls before submission.
    # _update alone bypasses this step and missed the original dropdown bug.
    error = form._validate(SimpleNamespace(value=frontend))
    assert error is None, error
    form._update(frontend)

def fixture_client(request, key):
    sent.append(request)
    context = json.loads(request["messages"][1]["content"])
    pending = context["pending_sections"]
    section = pending[0] if pending else "done"
    ids = []
    for row in context["public_offer_catalog"][:6]:
        ids.append(row["id"])
    return {"next_section": section, "question": "Please confirm your " + section + " entries.", "offer_ids": ids}


def fixture_step(connection, completed, goals, guided):
    return guide_step(connection, completed, goals, guided, client=fixture_client,
                      settings_override={"OPENROUTER_API_KEY": "fixture-key", "OPENROUTER_MODEL": "fixture/model"})


app = runpy.run_path(str(Path(__file__).parent / "app.py"))["app"]
_, defaults = app.run()
state_names = ["get_guide_state", "set_guide_state", "get_setup_defaults", "set_setup_defaults",
               "get_custom_expenses", "set_custom_expenses", "get_active_tab", "set_active_tab"]
states = {name: defaults[name] for name in state_names}
input_names = ["actual_pay", "filing", "health", "hsa", "pay_mode", "posttax", "retirement", "salary",
               "tax_zip", "tax_state_override", "award", "children", "housing", "housing_form", "housing_mode",
               "income_mode", "other_income", "parents", "rating", "spouse", "expense_inputs"]
manual = {name: defaults[name] for name in input_names}
defaults["save_custom_expense"]({"name": "Pet care", "amount": 25})
with patch("guide_ui.guide_step", side_effect=fixture_step):
    defaults["guide_controls"]["start_form"]._update({"request": "Vacation and sneakers. My private salary is 991234.", "goals": [], "guided": True})
    _, pay = app.run(defs={**states, **manual})
    assert states["get_guide_state"]()["plan"]["next_section"] == "pay"
    assert "actual_pay" not in pay["guide_controls"]["answer_form"].element.elements
    calls_before_switch = len(sent)
    pay["guide_controls"]["pay_mode"]._update(["Enter actual take-home pay"])
    _, stub_mode = app.run(defs={**states, **manual})
    assert set(stub_mode["guide_controls"]["answer_form"].element.elements) == {"actual_pay"}
    assert stub_mode["guide_controls"]["answer_form"]._validate(SimpleNamespace(value={"actual_pay": 4000})) is None
    stub_mode["guide_controls"]["pay_mode"]._update(["Calculate from annual salary"])
    _, pay = app.run(defs={**states, **manual})
    assert len(sent) == calls_before_switch  # changing a form option does not make an AI call
    submit_form(pay["guide_controls"]["answer_form"], {
        "tax_zip": "22923",
        "tax_state_override": ["Use ZIP result"], "filing": ["Single"], "salary": 80000,
        "retirement": 5, "health": 1200, "hsa": 1000, "posttax": 0,
    })
    _, benefits = app.run(defs={**states, **manual})
    assert states["get_guide_state"]()["plan"]["next_section"] == "benefits"
    submit_form(benefits["guide_controls"]["answer_form"], {
        "income_mode": ["Estimate from rating"], "rating": ["60"], "spouse": False,
        "parents": ["0"], "children": 0, "award": 0, "housing": 1200, "other_income": 300,
    })
    _, expenses = app.run(defs={**states, **manual})
    assert states["get_guide_state"]()["plan"]["next_section"] == "expenses"
    submit_form(expenses["guide_controls"]["answer_form"], {"Housing": 1600, "Utilities": 100, "Food": 400, "Transportation": 150, "Insurance": 50})
    _, reviewed = app.run(defs={**states, **manual})
    assert states["get_guide_state"]()["plan"]["next_section"] == "done"
    assert reviewed["salary"].value == 0  # draft did not silently change budget fields
    reviewed["guide_controls"]["apply_button"]._update(None)
    _, applied = app.run(defs=states)
    assert applied["salary"].value == 80000 and applied["tax_zip"].value == "22923"
    assert applied["rating"].value == 60 and applied["housing"].value == 1200
    assert applied["expense_inputs"]["Food"].value == 400
    assert len(applied["get_custom_expenses"]()) == 1
    assert applied["monthly_totals"] == {"income_cents": 773776, "expense_cents": 232500, "remaining_cents": 541276}
    applied["app_tabs"]._update("3")
    _, selected_tab = app.run(defs=states)
    assert selected_tab["app_tabs"].value == "Expenses"
    selected_tab["assistant_actions"]["restart"]()
    _, cleared = app.run(defs=states)
    assert cleared["salary"].value == 80000  # clearing draft does not clear applied inputs
for request in sent:
    data = request["messages"][1]["content"]
    for private_value in ("991234", "80000", "22923", "1200", "Pet care"):
        assert private_value not in data
print("Marimo: pay -> benefits -> expenses -> review -> explicit apply reaches the budget; custom expenses and selected tab persist. Financial answers stay local. PASS.")

with patch("guide_ui.guide_step", side_effect=GuideError("AI unavailable")):
    cleared["guide_controls"]["start_form"]._update({"request": "vacation", "goals": [], "guided": False})
    _, fallback = app.run(defs=states)
    assert fallback["get_guide_state"]()["plan"]["source"] == "Local guide (AI unavailable)"
    assert fallback["get_guide_state"]()["plan"]["next_section"] == "done"
    assert len(fallback["get_guide_state"]()["plan"]["offer_ids"]) == 3
print("Outage/missing-key path: explicitly labeled local guide; travel links remain available without completing a budget. PASS.")

if "--live" in sys.argv:
    live, _ = guide_step(database, [], ["Travel", "Footwear"])
    assert live["source"] == "AI guide" and live["offer_ids"]
    print("Live OpenRouter: permitted model returned a validated question and verified offer IDs using public metadata only. PASS.")
