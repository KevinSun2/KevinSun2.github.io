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
from guide_forms import merged_setup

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
discount_payload = build_request([], ["Travel", "Footwear"], candidates, guided=False)
discount_reply = {**good, "next_section": "done", "question": ""}
assert validate_reply(discount_reply, discount_payload, candidates)["offer_ids"] == good["offer_ids"]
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
defaults["save_custom_expense"]({"name": "Pet care", "amount": 25})
assert defaults["app_tabs"].value == "Budget"
assert "marimo-sidebar" in defaults["assistant_panel"].text


def chat(controls, message):
    form = controls["guide_controls"]["composer"]
    assert form._validate(SimpleNamespace(value=message)) is None
    form._update(message)


with patch("guide_ui.guide_step", side_effect=fixture_step):
    for message in ("Estimate my take-home pay", "salary", "80k", "not a ZIP"):
        chat(defaults, message)
    assert "five-digit" in states["get_guide_state"]()["history"][-1][1]
    chat(defaults, "Vacation and sneakers. My private salary is 991234.")
    reply = states["get_guide_state"]()["history"][-1]
    assert "AI guide" in reply[1] and "ZIP" in reply[1] and len(reply[2]) >= 2
    for message in ("22923", "single", "4%", "back", "5%", "1200", "1000", "0"):
        chat(defaults, message)
    assert "4,751.08" in states["get_guide_state"]()["history"][-1][1]
    for message in ("VA benefits", "rating", "60%", "no", "0", "0", "1200", "300",
                    "Expenses", "1600", "100", "400", "150", "50"):
        chat(defaults, message)
    assert len(sent) == 1
    _, reviewed = app.run(defs=states)
    assert reviewed["salary"].value == 0
    reviewed["guide_controls"]["apply_button"]._update(None)
    _, applied = app.run(defs=states)
    assert applied["monthly_totals"] == {"income_cents": 773776, "expense_cents": 232500, "remaining_cents": 541276}
    assert applied["tax_zip"].value == "22923" and len(applied["get_custom_expenses"]()) == 1
    applied["app_tabs"]._update("2")
    _, selected = app.run(defs=states)
    assert selected["app_tabs"].value == "Expenses"
    for message in ("pay", "paystub", "4000.25"):
        chat(selected, message)
    selected["assistant_actions"]["apply"]()
    _, stub = app.run(defs=states)
    assert stub["salary_income_cents"] == 400025 and stub["salary"].value == 80000
    for message in ("VA benefits", "award", "950", "keep", "0"):
        chat(stub, message)
    answers = states["get_guide_state"]()["answers"]
    result = merged_setup({"housing_mode": "Look up VA housing rate", "housing": 100}, answers)
    assert result["housing_mode"] == "Look up VA housing rate" and result["housing"] == 100
    stub["assistant_actions"]["reset"]()
    _, cleared = app.run(defs=states)
    assert cleared["get_guide_state"]()["history"] == [] and cleared["salary_income_cents"] == 400025
assert all(value not in sent[0]["messages"][1]["content"] for value in ("991234", "80000", "22923", "1200", "Pet care", "vacation"))
print("Sidebar chat, salary preview, correction, discount interruption, reviewed apply, custom expenses and draft clearing PASS.")

with patch("guide_ui.guide_step", side_effect=GuideError("AI unavailable")):
    chat(cleared, "vacation")
    turn = cleared["get_guide_state"]()["history"][-1]
    assert "Local guide" in turn[1] and len(turn[2]) == 3
print("Missing-key fallback provides labeled travel links without a budget. PASS.")

if "--live" in sys.argv:
    live, _ = guide_step(database, [], ["Travel", "Footwear"], guided=False)
    assert live["source"] == "AI guide" and live["offer_ids"]
    print("Live OpenRouter: discount-only request returned verified offer IDs using public metadata only. PASS.")
