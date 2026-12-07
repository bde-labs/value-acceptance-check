from typing import List, Tuple

from .model import Row
from .rules import FEATURE_REASONS, PD_MONTHS, PROPERTY_REASONS, VALUE_LIMIT, add_months, offer_last_day

SFC_FOR = {"VA": "801", "VA+PD": "774"}


def evaluate(row: Row, rule: str) -> List[Tuple[str, str]]:
    """Every stated reason the offer cannot be used, as (reason code, text) pairs."""
    out: List[Tuple[str, str]] = []
    if row.units >= 2:
        out.append(("units-2-4", "%d units; value acceptance needs a 1-unit property" % row.units))
    if row.property_type in PROPERTY_REASONS:
        out.append((row.property_type, PROPERTY_REASONS[row.property_type]))
    for f in row.features:
        out.append((f.replace("_", "-"), FEATURE_REASONS[f]))
    if row.gift_of_equity:
        out.append(("gift-of-equity", "gift of equity"))
    if row.du_recommendation == "ineligible":
        out.append(("du-ineligible", "DU recommendation is Ineligible"))
    if row.underwriting == "manual":
        out.append(("manual-underwriting", "manually underwritten"))
    top = max(row.purchase_price, row.estimated_value)
    if top >= VALUE_LIMIT:
        out.append(("value-limit", "%s is 1000000.00 or more (price %s, estimated value %s)" % (top, row.purchase_price, row.estimated_value)))
    if row.appraisal_obtained:
        out.append(("appraisal-obtained", "an appraisal was obtained, which blocks %s" % row.offer_type))
    if row.rental_income_used and (row.offer_type == "VA" or row.occupancy == "investment"):
        out.append(("rental-income-used", "subject rental income was used, which blocks %s%s" % (
            row.offer_type, "" if row.offer_type == "VA" else " on an investment property")))
    last = offer_last_day(row.offer_date, rule)
    if row.note_date > last:
        span = "120 days" if rule == "days120" else "4 calendar months"
        out.append(("offer-age", "note date %s is after %s, the offer date %s plus %s under the %s rule" % (row.note_date, last, row.offer_date, span, rule)))
    want = SFC_FOR[row.offer_type]
    if row.sfc != want:
        out.append(("sfc-code", "%s needs SFC %s, delivered %s" % (row.offer_type, want, row.sfc or "none")))
    if row.offer_type == "VA+PD":
        pd = row.property_data_date
        if pd is None:
            out.append(("property-data-missing", "VA+PD needs a property data date"))
        elif pd > row.note_date:
            out.append(("property-data-after-note", "property data date %s is after note date %s" % (pd, row.note_date)))
        elif row.note_date > add_months(pd, PD_MONTHS):
            out.append(("property-data-stale", "note date %s is more than 12 months after property data date %s" % (row.note_date, pd)))
    return out
