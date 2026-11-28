"""Read a bounded public holiday listing from the fixed Nager.Date endpoint."""

from datetime import date
import http.client
import json
from urllib.error import HTTPError
from urllib.request import Request, build_opener

from .transport import NoRedirect

COUNTRIES = ("AT", "CA", "DE", "GB", "US")
YEARS = ("2025", "2026", "2027", "2028")
BASE_URL = "https://date.nager.at/api/v3/PublicHolidays"
MAX_BYTES = 65_536


class TransientToolError(RuntimeError):
    """The retryable, idempotent connector failed."""


def public_holidays(country: str, year: str) -> dict:
    if country not in COUNTRIES or year not in YEARS:
        raise ValueError("Unsupported holiday country or year.")
    outgoing = Request(f"{BASE_URL}/{year}/{country}", headers={"Accept": "application/json"})
    try:
        with build_opener(NoRedirect()).open(outgoing, timeout=4) as response:
            body = response.read(MAX_BYTES + 1)
    except HTTPError as error:
        if error.code == 429 or error.code >= 500:
            raise TransientToolError("Holiday listing is temporarily unavailable.") from None
        raise ValueError("Holiday request failed.") from None
    except (OSError, http.client.HTTPException):
        raise TransientToolError("Holiday listing is temporarily unavailable.") from None
    try:
        if len(body) > MAX_BYTES:
            raise ValueError
        records = json.loads(body)
        if type(records) is not list or len(records) > 366:
            raise ValueError
        dates = sorted(item["date"] for item in records)
        if any(date.fromisoformat(day).year != int(year) or len(day) != 10 for day in dates):
            raise ValueError
    except (KeyError, ValueError, TypeError, RecursionError):
        raise ValueError("Invalid holiday listing.") from None
    return {"entry_count": len(dates), "first_date": dates[0] if dates else ""}
