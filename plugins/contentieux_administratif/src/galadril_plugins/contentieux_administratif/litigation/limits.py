"""Extract bounded French deadline clauses, preserving uncertainty and local precision."""

import re
from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime

from .computation import ReceiptDate, Regime, TeleRecours, compute_day
from .conditions import Record

_MONTHS: Sequence[str] = (
    "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
)
_WEEKDAYS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
_NUMBERS = {
    word: i
    for i, word in enumerate(
        "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
    )
} | {
    "une": 1,
    "vingt": 20,
    "trente": 30,
    "quarante-huit": 48,
    "vingt-quatre": 24,
}
_RAW_DATE = re.compile(
    r"\b\d{1,2}(?:er)?[ ./-](?:\d{1,2}|"
    + "|".join(_MONTHS)
    + r")[ ./-]\d{4}\b",
    re.I,
)
_DATE = re.compile(
    r"\b(?:au plus tard (?:le|au)|jusqu['’]au|(?:reportée?|prolongée?|prorogée?|fixée?) au|pour le|date (?:limite|butoir) *:? *(?:le)?|"
    r"(?:clôture|clôturée?|échéance|expir(?:e|ant)|avant|fixée?) +(?:de l['’]instruction +)?(?:est +)?(?:fixée? +)?(?:au|le)|"
    r"(?:répondre|produire|communiquer|transmettre) le)\s+"
    r"(?:(?P<weekday>" + "|".join(_WEEKDAYS) + r") +)?"
    r"(?P<day>\d{1,2})(?:er)?[ ./-](?P<month>\d{1,2}|"
    + "|".join(_MONTHS)
    + r")[ ./-](?P<year>\d{4})\b"
    r"(?:\s*,?\s*(?:à\s*)?(?P<hour>\d{1,2})\s*(?P<separator>h(?:eures?)?|:)\s*(?P<minute>\d{1,})?)?",
    re.I,
)
_PERIOD = re.compile(
    r"\b(?:sous|dans(?: les)?|délai(?: maximal)?(?: de)?|disposez de|imparti de)\s*:?\s*"
    r"(?P<number>\d{1,3}|" + "|".join(_NUMBERS) + r")(?:\s*\(\d{1,3}\))?\s+"
    r"(?P<unit>jours?|heures?|semaines?|mois)(?:\s+(?P<special>ouvrés?|ouvrables?|francs?|utiles?))?\b",
    re.I,
)


class Context(Record):
    """Related constraint, never a substitution for a missing deadline."""

    purpose: str
    day: date


class Limit(Record):
    """Verbatim anchors refer only to the scoped receipt, not to the mailbox."""

    clauses: tuple[str, ...]
    notices: tuple[str, ...] = ()
    dates: tuple[str, ...] = ()
    trigger: Literal["fixed", "notification", "review"] = "review"
    confidence: Literal["attested", "candidate", "uncertain"] = "uncertain"
    legal_start: date | None = None
    legal_day: date | None = None
    receipt: ReceiptDate | None = None
    rule: Regime | None = None
    nature: Literal[
        "absent", "implicit", "indicative", "express", "uncertain"
    ] = "uncertain"
    attested: AwareDatetime | None = None
    basis: Literal["explicit", "relative", "confirmed", "review"]
    day: date | None = None
    instant: AwareDatetime | None = None
    review: str = ""


class Countdown(Record):
    """Civil day distance is distinct from a signed elapsed-time interval."""

    event: str
    purpose: str
    day: date | None
    legal_start: date | None = None
    legal_day: date | None = None
    context: tuple[Context, ...] = ()
    remaining_days: int | None
    remaining_seconds: int | None
    review: str


def court_clock(zone: str | None) -> ZoneInfo | None:
    """Never infer a tribunal's civil time from the worker clock."""
    if zone is None:
        return None
    try:
        return ZoneInfo(zone)
    except (ValueError, ZoneInfoNotFoundError) as error:
        raise ValueError("Invalid court time zone") from error


def _fixed(match: re.Match[str], zone: ZoneInfo | None) -> Limit:
    clause = match[0].strip()
    month = match["month"].lower()
    day = date(
        int(match["year"]),
        int(month) if month.isdigit() else _MONTHS.index(month) + 1,
        int(match["day"]),
    )
    weekday = match["weekday"]
    if weekday and _WEEKDAYS[day.weekday()] != weekday.lower():
        return Limit(
            clauses=(clause,), basis="review", review="weekday_mismatch"
        )
    minute = match["minute"]
    tail = match.string[match.end() :].lstrip()
    if match["hour"] and (
        (match["separator"] == ":" and not minute)
        or (minute and len(minute) != 2)
        or re.match(
            r"(?:[:+−-]\s*\d|UTC|GMT|CET|CEST|heure\b|\(heure\b)", tail, re.I
        )
    ):
        return Limit(
            clauses=(clause,), basis="review", review="check_explicit_time"
        )
    if clause.lower().startswith("avant "):
        return Limit(
            clauses=(clause,), basis="review", review="exclusive_boundary"
        )
    if match["hour"] is None or zone is None:
        return Limit(
            clauses=(clause,),
            basis="explicit",
            day=day,
            review="check_time_or_zone",
        )
    stamp = datetime.combine(
        day, time(int(match["hour"]), int(match["minute"] or 0)), zone
    )
    if stamp.utcoffset() != stamp.replace(fold=1).utcoffset():
        return Limit(
            clauses=(clause,),
            basis="review",
            day=day,
            review="ambiguous_local_time",
        )
    return Limit(clauses=(clause,), basis="explicit", day=day, instant=stamp)


def _relative(
    match: re.Match[str],
    text: str,
    start: datetime | None,
    zone: ZoneInfo | None,
) -> Limit:
    number = match["number"].lower()
    n = int(number) if number.isdigit() else _NUMBERS[number]
    extra = re.search(r"\((\d+)\)", match[0])
    tail = text[match.end() :].lower().strip()
    if (
        not n
        or (extra and int(extra[1]) != n)
        or re.match(
            r"(?:à (?:compter|partir) (?!de (?:la |sa |cette |la présente )?(?:réception|notification)\b)|dès |suivant |après |avant )",
            tail,
        )
    ):
        return Limit(
            clauses=(match[0],), basis="review", review="check_counting_rule"
        )
    if match["special"]:
        return Limit(
            clauses=(match[0],), basis="review", review="check_special_unit"
        )
    if start is None:
        return Limit(
            clauses=(match[0],), basis="review", review="missing_notification"
        )
    local = start.astimezone(zone) if zone else start
    day = local.date()
    unit = match["unit"].lower()
    instant = None
    if unit == "mois":
        day = compute_day(
            day, Regime(rule="calendar", version="1", unit="months", count=n)
        )
    elif unit.startswith("heure"):
        instant = (local.astimezone(UTC) + timedelta(hours=n)).astimezone(
            local.tzinfo
        )
        day = instant.date()
    else:
        day += timedelta(days=n * (7 if unit.startswith("semaine") else 1))
    return Limit(
        clauses=(match[0],),
        basis="relative",
        day=day,
        instant=instant,
        review="verify_counting_and_extensions",
    )


def _candidate(
    text: str,
    notified: datetime | None,
    zone_name: str | None,
    confirmed: datetime | None,
) -> Limit:
    """Retain competing clauses without arbitrarily resolving them or inventing a cutoff."""
    zone = court_clock(zone_name)
    fixed = [m for m in _DATE.finditer(text)]
    periods = list(_PERIOD.finditer(text))
    clauses = tuple(m[0].strip() for m in (*fixed, *periods))[:8]
    try:
        if len(fixed) + len(periods) > 1:
            return Limit(
                clauses=clauses, basis="review", review="multiple_limits"
            )
        observed = (
            _fixed(fixed[0], zone)
            if fixed
            else _relative(periods[0], text, notified, zone)
            if periods
            else None
        )
    except (ValueError, OverflowError):
        return Limit(clauses=clauses, basis="review", review="invalid_limit")
    if confirmed:
        local = confirmed.astimezone(zone) if zone else confirmed
        if observed and (
            observed.basis == "review"
            or observed.day != local.date()
            or (observed.instant and observed.instant != confirmed)
        ):
            return Limit(
                clauses=clauses, basis="review", review="conflicting_limit"
            )
        return Limit(
            clauses=clauses, basis="confirmed", day=local.date(), instant=local
        )
    return observed or Limit(
        clauses=(), basis="review", review="no_limit_identified"
    )


_CONDITIONS = re.compile(
    r"(?:^|(?<=[.!?]))[^.!?]*(?:à défaut|désist|irrecev|sous réserve|en l.absence|à peine|si vous|à compter|faute de|réputé|passé ce délai|sauf |sanction|invité|destinataire|sous condition)[^.!?]*[.!?]?",
    re.I,
)
_PROMPT = re.compile(
    r"(?:dans les? )?(?:meilleurs?|plus brefs?) délais?|sans délai|dès que possible",
    re.I,
)


def _matches(rule: Regime, clause: str) -> bool:
    match = _PERIOD.fullmatch(clause)
    if not match:
        return False
    number = match["number"].lower()
    value = int(number) if number.isdigit() else _NUMBERS[number]
    unit = match["unit"].lower()
    special = (match["special"] or "").lower()
    return rule.count == value and (
        (unit == "mois" and rule.unit == "months")
        or (unit.startswith("semaine") and rule.unit == "weeks")
        or (
            unit.startswith("jour")
            and (
                (special.startswith("ouvré") and rule.unit == "working")
                or (special.startswith("franc") and rule.unit == "clear")
                or (not special and rule.unit in ("clear", "days", "working"))
            )
        )
    )


def extract(
    text: str,
    notified: datetime | None,
    zone_name: str | None,
    confirmed: datetime | None,
    delivery: TeleRecours | None = None,
    regime: Regime | None = None,
) -> Limit:
    """Derive a conservative start, retaining the actual receipt and explicit qualifications."""
    zone = court_clock(zone_name)
    start = delivery.posted if delivery else notified
    receipt = delivery.receipt(zone) if delivery and zone else None
    local = start.astimezone(zone) if start and zone else start
    legal = receipt.day if receipt else local.date() if local else None
    value = _candidate(text, start, zone_name, confirmed)
    dates = tuple(m[0] for m in _RAW_DATE.finditer(text))[:16]
    notices = tuple(m[0].strip()[:512] for m in _CONDITIONS.finditer(text))[:6]
    prompt = _PROMPT.search(text)
    indicative = re.search(
        r"indicati[fv]|prévisionnel|envisag[ée]|si possible|à titre provisoire",
        text,
        re.I,
    )
    nature = "express" if value.day else "uncertain"
    legal_day = None
    if not value.clauses and not confirmed:
        nature = "implicit" if prompt else "absent"
        if prompt:
            value = Limit(
                clauses=(prompt[0],), basis="review", review="prompt_action"
            )
    elif indicative and not confirmed:
        nature = "indicative"
        value = value.model_copy(
            update={
                "basis": "review",
                "review": "indicative_date",
                "instant": None,
            }
        )
    elif value.basis in ("explicit", "confirmed"):
        legal_day = value.day
    elif (
        regime
        and local
        and len(value.clauses) == 1
        and _matches(regime, value.clauses[0])
        and value.review
        in ("verify_counting_and_extensions", "check_special_unit")
    ):
        if not re.search(
            r"\b(?:après|avant|suivant|à (?:compter|partir) (?!de (?:la |sa |cette |la présente )?(?:réception|notification)\b))",
            text,
            re.I,
        ):
            conservative = compute_day(local.date(), regime)
            legal_day = compute_day(legal, regime) if legal else None
            value = value.model_copy(
                update={
                    "basis": "relative",
                    "day": conservative,
                    "review": "check_time" if legal_day else "check_receipt",
                }
            )
            nature = "express"
    if (
        value.basis == "relative"
        and not regime
        and value.review == "verify_counting_and_extensions"
    ):
        nature = "uncertain"
    if not confirmed and re.search(
        r"\b(si vous|si la |sous réserve|à condition|en cas de|sauf si|le cas échéant)\b",
        text,
        re.I,
    ):
        legal_day = None
        nature = "uncertain"
        value = value.model_copy(
            update={
                "basis": "review",
                "review": "check_condition",
                "instant": None,
            }
        )
    if (
        regime
        and value.clauses
        and value.basis != "explicit"
        and not _matches(regime, value.clauses[0])
    ):
        legal_day = None
        value = value.model_copy(
            update={
                "basis": "review",
                "review": "conflicting_rule",
                "instant": None,
            }
        )
    return value.model_copy(
        update={
            "notices": notices,
            "dates": dates,
            "trigger": "fixed"
            if value.basis == "explicit"
            else "notification"
            if value.basis == "relative"
            else "review",
            "confidence": "attested"
            if value.basis == "confirmed"
            else "candidate"
            if legal_day and not indicative
            else "uncertain",
            "receipt": receipt,
            "rule": regime,
            "nature": nature,
            "attested": confirmed,
            "legal_start": legal,
            "legal_day": legal_day,
        }
    )
