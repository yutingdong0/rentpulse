from dataclasses import replace
from decimal import Decimal

from rentpulse.filters import is_one_bedroom
from rentpulse.models import Apartment, Furnishing

unit = Apartment("ourdomain", "10", "20", "30", "A", "Loft", 1, Furnishing.UNKNOWN)


def test_unit_identity_ignores_marketing_changes_but_scopes_ids():
    assert unit.key == replace(unit, plan_id="22", base_rent_eur=Decimal(950)).key
    for field in ("provider", "property_id", "unit_id"):
        assert unit.key != replace(unit, **{field: "other"}).key


def test_only_bedroom_count_controls_matching():
    for furnishing in Furnishing:
        assert is_one_bedroom(replace(unit, furnishing=furnishing))
    for count in (0, 2):
        assert not is_one_bedroom(replace(unit, bedrooms=count))
