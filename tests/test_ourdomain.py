from decimal import Decimal
from pathlib import Path

import pytest

from rentpulse.filters import is_one_bedroom
from rentpulse.models import Furnishing
from rentpulse.ourdomain import ParseError, Plan, parse_units

fixtures = Path(__file__).parent / "fixtures"
south = (fixtures / "south.html").read_text(encoding="utf-8")
diemen = (fixtures / "diemen.html").read_text(encoding="utf-8")
url = "https://example.invalid/availableunits.aspx?myOlePropertyId=10&floorPlans=20"
plan = Plan("10", "20", 1)


def test_two_units_survive_one_plan_and_changing_query():
    units = parse_units(south, url, plan)
    assert units == parse_units(south, url + "&t=2", plan)
    assert [(a.unit_id, a.number, a.base_rent_eur) for a in units] == [
        ("31", "A", Decimal(2150)),
        ("32", "B", Decimal("1234.50")),
    ]
    assert all(map(is_one_bedroom, units))


@pytest.mark.parametrize(
    ("name", "beds", "furniture"),
    [
        ("Superior Plus Studio", 0, Furnishing.FURNISHED),
        ("1-Bedroom Loft", 1, Furnishing.UNFURNISHED),
        ("1-Bedroom Apartment", 1, Furnishing.FURNISHED),
        ("2 Bedroom Superior", 2, Furnishing.UNFURNISHED),
    ],
)
def test_diemen_variants(name, beds, furniture):
    html = (
        diemen.replace("Superior Plus Studio", name)
        .replace("0 Bedroom", f"{beds} Bedroom")
        .replace("Furnished", furniture.value.title())
    )
    (apartment,) = parse_units(html, url.replace("=20", "=40"), Plan("10", "40", beds))
    assert is_one_bedroom(apartment) == (beds == 1)
    assert apartment.furnishing == furniture
    assert apartment.base_rent_eur == 1500


def test_diemen_raw_results_rent():
    html = diemen.replace("<td>Base Rent</td>", '<th data-label="Rent">Rent</th>')
    (apartment,) = parse_units(html, url.replace("=20", "=40"), Plan("10", "40", 0))
    assert apartment.number == "D"
    assert apartment.base_rent_eur == Decimal(1500)


@pytest.mark.parametrize(
    "html",
    [
        "",
        "<h1>Sign in</h1>",
        south.split("unitrow")[0],
        south.replace("unitrow_32", "unitrow_31"),
        south.replace("unitrow_32", "missing"),
        south.replace("divFPH_20", "divFPH_21"),
        south.replace("1 Bedroom", "2 Bedrooms"),
        south.replace("1 Bed Superior", "Superior Studio"),
        south.replace("<button>", "<button disabled>"),
        south.replace("<td>#B</td>", ""),
    ],
)
def test_invalid_or_partial_page_never_means_empty(html):
    with pytest.raises(ParseError):
        parse_units(html, url, plan)


@pytest.mark.parametrize(
    "wrong_url", [url.replace("=10", "=11"), url + "&floorPlans=21"]
)
def test_query_must_agree_with_selected_plan(wrong_url):
    with pytest.raises(ParseError):
        parse_units(south, wrong_url, plan)
