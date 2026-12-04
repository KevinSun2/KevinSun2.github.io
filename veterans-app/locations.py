"""Resolve ZIPs locally; no financial or location input leaves the app."""

import csv
import json
import re
from pathlib import Path

DATA = Path(__file__).parent / "data"
ZIP_SOURCE = json.loads((DATA / "zip-states-source.json").read_text(encoding="utf-8"))
STATE_DATA = json.loads((DATA / "state-tax-rules-2026.json").read_text(encoding="utf-8"))
STATES = STATE_DATA["states"]
with (DATA / "zip-states.csv").open(newline="", encoding="utf-8") as source:
    ZIP_STATES = {row["zip"]: row["states"].split("|") for row in csv.DictReader(source)}
STATE_OPTIONS = {"Use ZIP result": ""}
STATE_OPTIONS.update({rules["name"]: code for code, rules in sorted(STATES.items(), key=lambda pair: pair[1]["name"])})


def state_for_zip(zipcode, override=""):
    """An explicit state selection also handles missing/new/military ZIPs."""
    if override:
        if override not in STATES:
            raise ValueError("Choose a state or the District of Columbia.")
        return override
    zipcode = str(zipcode).strip()
    if not re.fullmatch(r"[0-9]{5}", zipcode):
        raise ValueError("Enter a five-digit home/work ZIP, including any leading zero, or select a state override.")
    matches = ZIP_STATES.get(zipcode, [])
    if not matches:
        raise ValueError("This ZIP is not in the local reference. Check it or select your state in the override field.")
    if len(matches) != 1:
        raise ValueError("This ZIP matches more than one state. Select the correct state in the override field.")
    return matches[0]
