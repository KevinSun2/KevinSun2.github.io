"""Public VA GI Bill data; no account access or personal financial inputs."""

import json
import re
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from benefits import to_cents

VA_API = "https://api.va.gov/v0/gi"
HOUSING_SOURCE = "https://www.va.gov/education/benefit-rates/post-9-11-gi-bill-rates/"


def read_public_json(url):
    request = Request(url, headers={"Accept": "application/json",
                                   "User-Agent": "VeteranBenefitsStudentProject/0.2"})
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read(1_000_000))
    except HTTPError as error:
        if error.code == 404:
            raise ValueError("VA has no rate for that ZIP code. Check the school ZIP or use your actual award.") from None
        raise ValueError("VA's rate service is unavailable. Try again or enter your actual award.") from None
    except (URLError, TimeoutError, OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("Could not reach VA's rate service. Try again or enter your actual award.") from None


def parse_reference(constants_payload, zipcode_payload=None, school_zip=""):
    """Reject missing or malformed data instead of treating an unavailable rate as zero."""
    try:
        constants = {row["attributes"]["name"]: row["attributes"]["value"]
                     for row in constants_payload["data"]}
        year = int(constants["FISCALYEAR"])
        if not 2000 <= year <= 2100:
            raise ValueError()
        if zipcode_payload is None:
            base_cents = to_cents(Decimal(str(constants["AVGVABAH"])) / 2)
            area = "Online-only (half the national average)"
        else:
            attributes = zipcode_payload["data"]["attributes"]
            if attributes["zip_code"] != school_zip:
                raise ValueError()
            base_cents = to_cents(attributes["mha_rate"])
            area = str(attributes["mha_name"])
        if base_cents <= 0:
            raise ValueError()
        return {"base_cents": base_cents, "area": area, "year": year,
                "data_published": constants_payload["meta"]["version"]["created_at"],
                "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": HOUSING_SOURCE}
    except (KeyError, TypeError, ValueError, ArithmeticError):
        raise ValueError("VA returned an unexpected rate format. Use your actual award until the lookup is available.") from None


def fetch_housing_reference(school_zip="", online=False, reader=read_public_json):
    """Called only on form submission. Only the training ZIP goes to VA."""
    school_zip = school_zip.strip()
    if not online and not re.fullmatch(r"[0-9]{5}", school_zip):
        raise ValueError("Enter your school's five-digit training ZIP code, including any leading zero.")
    constants = reader(f"{VA_API}/calculator_constants")
    zipcode = None if online else reader(f"{VA_API}/zipcode_rates/{school_zip}")
    return parse_reference(constants, zipcode, school_zip)


def housing_cents(base_cents, eligibility, pursuit, payable_days, eligible=True):
    """Standard post-2018 Chapter 33 estimate; VA uses a 30-day month."""
    eligibility, pursuit = Decimal(str(eligibility)), Decimal(str(pursuit))
    if eligibility not in (50, 60, 70, 80, 90, 100):
        raise ValueError("Choose the eligibility percentage on your VA education award.")
    if not pursuit.is_finite() or not 0 <= pursuit <= 100:
        raise ValueError("Rate of pursuit must be from 0% to 100%.")
    if not isinstance(payable_days, int) or not 0 <= payable_days <= 30 or base_cents < 0:
        raise ValueError("Use 0 to 30 payable days in VA's 30-day month.")
    if not eligible or pursuit <= 50 or payable_days == 0:
        return 0
    rounded_pursuit = (pursuit / 10).quantize(Decimal("1"), rounding=ROUND_HALF_UP) / 10
    amount = Decimal(base_cents) * eligibility / 100 * rounded_pursuit * payable_days / 30
    return int(amount.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
