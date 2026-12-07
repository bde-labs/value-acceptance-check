"""Fannie Mae Selling Guide B4-1.4-10 and B4-1.4-11 (value acceptance, and value acceptance + property data), restated.

The Guide does not say how "four months" are counted, so two rules are offered: calendar (add 4 calendar months, clamp to month end)
and days120 (add 120 days)."""
import calendar
import datetime
from decimal import Decimal
from typing import Dict

VALUE_LIMIT = Decimal("1000000")
OFFER_MONTHS = 4
PD_MONTHS = 12
OFFER_DAYS = 120
MONTH_RULES = ("calendar", "days120")

PROPERTY_REASONS: Dict[str, str] = {
    "coop": "co-op property",
    "manufactured": "manufactured home",
}
FEATURE_REASONS: Dict[str, str] = {
    "proposed_construction": "proposed construction",
    "construction_to_perm": "construction-to-permanent loan",
    "homestyle": "HomeStyle loan",
    "leasehold": "leasehold estate",
    "tx_50a6": "Texas 50(a)(6) loan",
    "resale_restricted": "resale-restricted property",
    "affordable_ltv": "Affordable LTV loan",
}


def add_months(d: datetime.date, months: int) -> datetime.date:
    """Add calendar months and clamp the day to the end of the target month."""
    index = d.year * 12 + (d.month - 1) + months
    year, month = index // 12, index % 12 + 1
    return datetime.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def offer_last_day(offer: datetime.date, rule: str) -> datetime.date:
    if rule == "days120":
        return offer + datetime.timedelta(days=OFFER_DAYS)
    return add_months(offer, OFFER_MONTHS)
