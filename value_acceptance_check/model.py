import csv
import datetime
import io
import string
from decimal import Decimal, InvalidOperation
from typing import Dict, List, NamedTuple, Optional, Tuple

from .rules import FEATURE_REASONS

MAX_BYTES = 1000000
MAX_ROWS = 1000
COLUMNS = ("casefile_id", "offer_type", "offer_date", "note_date", "units", "property_type", "occupancy", "loan_feature", "purchase_price",
           "estimated_value", "du_recommendation", "underwriting", "gift_of_equity", "appraisal_obtained", "subject_rental_income_used",
           "sfc_delivered", "property_data_date")
OFFER_TYPES = ("VA", "VA+PD")
PROPERTY_TYPES = ("sfr", "condo", "pud", "coop", "manufactured")
OCCUPANCIES = ("principal", "second_home", "investment")
DU_RECOMMENDATIONS = ("approve_eligible", "refer_eligible", "ineligible")
UNDERWRITING = ("du", "manual")
YES_NO = ("yes", "no")


class InputError(Exception):
    pass


class Row(NamedTuple):
    casefile_id: str
    offer_type: str
    offer_date: datetime.date
    note_date: datetime.date
    units: int
    property_type: str
    occupancy: str
    features: Tuple[str, ...]
    purchase_price: Decimal
    estimated_value: Decimal
    du_recommendation: str
    underwriting: str
    gift_of_equity: bool
    appraisal_obtained: bool
    rental_income_used: bool
    sfc: str
    property_data_date: Optional[datetime.date]


def show(text: str) -> str:
    return "".join(c if 32 <= ord(c) < 127 else "?" for c in text)[:40]


def choice(value: str, what: str, allowed: Tuple[str, ...]) -> str:
    if value not in allowed:
        raise InputError("%s must be one of %s" % (what, ", ".join(allowed)))
    return value


def money(value: str, what: str, optional: bool) -> Decimal:
    if value == "" and optional:
        return Decimal(0)
    parts = value.split(".")
    ok = 1 <= len(parts) <= 2 and all(p != "" and all(c in string.digits for c in p) for p in parts)
    if not ok or len(parts[0]) > 12 or (len(parts) == 2 and len(parts[1]) > 2):
        raise InputError("%s must be a non-negative decimal with at most 2 decimals" % what)
    try:
        result = Decimal(value)
    except InvalidOperation:
        raise InputError("%s is not a number" % what)
    if result == 0:
        raise InputError("%s must be greater than 0" % what)
    return result


def day(value: str, what: str) -> datetime.date:
    ok = len(value) == 10 and value[4] == "-" and value[7] == "-" and all(c in string.digits for c in value[:4] + value[5:7] + value[8:])
    if not ok:
        raise InputError("%s must be a date written YYYY-MM-DD" % what)
    try:
        d = datetime.date(int(value[:4]), int(value[5:7]), int(value[8:]))
    except ValueError:
        raise InputError("%s is not a real date" % what)
    if not 2000 <= d.year <= 2090:
        raise InputError("%s must be in the years 2000 to 2090" % what)
    return d


def parse_row(cells: Dict[str, str], where: str) -> Row:
    cid = cells["casefile_id"]
    if not 1 <= len(cid) <= 20 or not all(c in string.ascii_letters + string.digits + "_-" for c in cid):
        raise InputError("%s: casefile_id must be 1 to 20 letters, digits, - or _" % where)
    try:
        offer, note = day(cells["offer_date"], "offer_date"), day(cells["note_date"], "note_date")
        if note < offer:
            raise InputError("note_date is before offer_date")
        units = int(choice(cells["units"], "units", ("1", "2", "3", "4")))
        features: List[str] = [] if cells["loan_feature"] == "" else cells["loan_feature"].split(";")
        for f in features:
            choice(f, "loan_feature", tuple(FEATURE_REASONS))
        if len(set(features)) != len(features):
            raise InputError("loan_feature lists a feature twice")
        pd_text = cells["property_data_date"]
        sfc = cells["sfc_delivered"]
        if sfc != "" and not (len(sfc) == 3 and all(c in string.digits for c in sfc)):
            raise InputError("sfc_delivered must be empty or 3 digits")
        return Row(cid, choice(cells["offer_type"], "offer_type", OFFER_TYPES), offer, note, units,
                   choice(cells["property_type"], "property_type", PROPERTY_TYPES), choice(cells["occupancy"], "occupancy", OCCUPANCIES), tuple(features),
                   money(cells["purchase_price"], "purchase_price", True), money(cells["estimated_value"], "estimated_value", False),
                   choice(cells["du_recommendation"], "du_recommendation", DU_RECOMMENDATIONS), choice(cells["underwriting"], "underwriting", UNDERWRITING),
                   choice(cells["gift_of_equity"], "gift_of_equity", YES_NO) == "yes", choice(cells["appraisal_obtained"], "appraisal_obtained", YES_NO) == "yes",
                   choice(cells["subject_rental_income_used"], "subject_rental_income_used", YES_NO) == "yes", sfc,
                   day(pd_text, "property_data_date") if pd_text != "" else None)
    except InputError as exc:
        raise InputError("%s: %s" % (where, exc))


def load_rows(data: bytes) -> List[Row]:
    if len(data) > MAX_BYTES:
        raise InputError("file is larger than %d bytes" % MAX_BYTES)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise InputError("not valid UTF-8")
    if chr(0) in text:
        raise InputError("file contains a NUL character")
    try:
        table = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error:
        raise InputError("not valid CSV")
    if not table or tuple(table[0]) != COLUMNS:
        raise InputError("the header must be exactly " + ",".join(COLUMNS))
    body = table[1:]
    if not 1 <= len(body) <= MAX_ROWS:
        raise InputError("the file must have 1 to %d casefile rows" % MAX_ROWS)
    rows: List[Row] = []
    for i, cells in enumerate(body, 2):
        if len(cells) != len(COLUMNS):
            raise InputError("line %d: expected %d columns" % (i, len(COLUMNS)))
        rows.append(parse_row(dict(zip(COLUMNS, cells)), "line %d" % i))
    if len(set(r.casefile_id for r in rows)) != len(rows):
        raise InputError("casefile_id values must be unique")
    return rows
