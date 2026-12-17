"""Parse a single rendered OurDomain result. No network or state changes."""

import re
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, Tag

from .models import Apartment, Furnishing


class ParseError(ValueError):
    """The observation is incomplete or contradictory. Retain prior state."""


def _text(tag: Tag) -> str:
    return " ".join(tag.stripped_strings).strip()


def _actions(tag: Tag) -> set[str]:
    return {
        (b.get("value") or _text(b)).strip().casefold()
        for b in tag.select("button, input[type=button], input[type=submit]")
        if not b.has_attr("disabled")
        and b.get("aria-disabled") != "true"
        and not b.find_parent(attrs={"hidden": True})
        and not b.has_attr("hidden")
    }


class PlanAction(StrEnum):
    CHECK = "check availability"
    REGISTER = "get notified"
    FULL = "fully booked"


@dataclass(frozen=True)
class Listing:
    name: str
    bedrooms: int
    action: PlanAction
    plan_id: str | None = None


def _validate_name(name: str, bedrooms: int) -> None:
    if not name:
        raise ParseError("Missing plan name")
    for label in re.finditer(r"\b(?:studio|(\d+)[- ]+bed(?:room)?s?)\b", name.lower()):
        if int(label[1] or 0) != bedrooms:
            raise ParseError("Plan name contradicts bedroom count")


def _listing(name: str, bed: str, scope: Tag, plan_id: str | None = None) -> Listing:
    if bed.casefold() == "studio":
        bed = "0"
    if not bed.isdecimal():
        raise ParseError("Unknown bedroom count")
    _validate_name(name, int(bed))
    actions = {
        re.sub(r"^check availability \d+$", "check availability", a)
        for a in _actions(scope)
    }
    if len(actions) != 1 or not actions <= set(PlanAction):
        raise ParseError("Missing or ambiguous plan action")
    return Listing(name, int(bed), PlanAction(actions.pop()), plan_id)


def parse_south_panel(html: str) -> Listing:
    """Read one selected South East panel, never the entire tab collection."""
    panels = BeautifulSoup(html, "html.parser").select('[id^="FP_Detail_"]')
    if len(panels) != 1:
        raise ParseError("Expected one selected plan")
    panel = panels[0]
    plan_id = panel["id"].removeprefix("FP_Detail_")
    heading = panel.find("h2")
    beds = [
        cells[1]
        for row in panel.select("tr")
        if len(cells := row.find_all(["th", "td"])) == 2
        and _text(cells[0]).casefold() == "bed"
    ]
    if not plan_id.isdecimal() or not heading or len(beds) != 1:
        raise ParseError("Incomplete South East panel")
    return _listing(_text(heading), _text(beds[0]), panel, plan_id)


def parse_diemen_table(html: str) -> list[Listing]:
    """Read one desktop plan table without inferring numeric IDs from row order."""
    tables = BeautifulSoup(html, "html.parser").find_all("table")
    if len(tables) != 1 or len(rows := tables[0].find_all("tr")) < 2:
        raise ParseError("Expected one populated Diemen table")
    headers = [_text(c).casefold() for c in rows[0].find_all(["th", "td"])]
    headers = ["bed" if label == "beds" else label for label in headers]
    if not {"floor plan", "bed", "availability"} <= set(headers) or len(
        set(headers)
    ) != len(headers):
        raise ParseError("Invalid Diemen columns")
    listings = []
    for row in rows[1:]:
        cells = row.find_all(["th", "td"], recursive=False)
        if len(cells) != len(headers):
            raise ParseError("Incomplete Diemen plan")
        fields = dict(zip(headers, cells, strict=True))
        targets = {
            button["data-result-plan"]
            for button in fields["availability"].select(
                "[data-result-plan]:not([disabled])"
            )
        }
        if any(not target.isdecimal() for target in targets) or len(targets) > 1:
            raise ParseError("Ambiguous results destination")
        listings.append(
            _listing(
                _text(fields["floor plan"]),
                _text(fields["bed"]),
                fields["availability"],
                next(iter(targets), None),
            )
        )
    return listings


def _rent(value: str) -> Decimal | None:
    if re.fullmatch(r"€\s*(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{2})?", value):
        return Decimal(value[1:].strip().replace(".", "").replace(",", "."))
    return None


@dataclass(frozen=True)
class Plan:
    property_id: str
    plan_id: str
    bedrooms: int


def parse_units(html: str, url: str, expected: Plan) -> list[Apartment]:
    """Return bookable rows for one expected plan. Empty results are unverified."""
    query = parse_qs(urlsplit(url).query, keep_blank_values=True)
    if query.get("myOlePropertyId") != [expected.property_id] or query.get(
        "floorPlans"
    ) != [expected.plan_id]:
        raise ParseError("Unexpected property or plan")

    soup = BeautifulSoup(html, "html.parser")
    tables = soup.select('table[id^="divFPH_"]')
    if len(tables) != 1 or tables[0]["id"] != f"divFPH_{expected.plan_id}":
        raise ParseError("Missing or unexpected results table")
    table = tables[0]
    heading = table.find_previous(["h2", "h3"])
    match = re.search(
        r"Floor Plan\s*:\s*(.+?)\s*-\s*(\d+)\s+Bedrooms?\b",
        _text(heading) if heading else "",
        re.IGNORECASE,
    )
    if not match or int(match[2]) != expected.bedrooms:
        raise ParseError("Missing or conflicting bedroom count")
    name = match[1]
    _validate_name(name, expected.bedrooms)
    furniture = re.search(r"\b(unfurnished|furnished)\b", name.lower())
    furnishing = Furnishing(furniture[1]) if furniture else Furnishing.UNKNOWN

    rows = table.find_all("tr")
    if len(rows) < 2:
        raise ParseError("No verified inventory rows")
    headers = [_text(c).casefold() for c in rows[0].find_all(["th", "td"])]
    if not {"apartment", "action"} <= set(headers) or len(headers) != len(set(headers)):
        raise ParseError("Missing or ambiguous columns")

    units = {}
    for row in rows[1:]:
        unit = re.fullmatch(r"unitrow_(\d+)", row.get("id", ""))
        cells = row.find_all(["td", "th"], recursive=False)
        if not unit or len(cells) != len(headers):
            raise ParseError("Incomplete unit row")
        fields = dict(zip(headers, cells, strict=True))
        number = _text(fields["apartment"]).removeprefix("#").strip()
        if not number or _actions(fields["action"]) != {"book now"}:
            raise ParseError("Missing apartment number or booking action")
        rent_cell = fields.get("base rent", fields.get("rent"))
        apartment = Apartment(
            provider="ourdomain",
            property_id=expected.property_id,
            plan_id=expected.plan_id,
            unit_id=unit[1],
            number=number,
            plan_name=name,
            bedrooms=expected.bedrooms,
            furnishing=furnishing,
            base_rent_eur=_rent(_text(rent_cell)) if rent_cell is not None else None,
        )
        if units.setdefault(apartment.key, apartment) != apartment:
            raise ParseError("Conflicting unit rows")
    return list(units.values())
