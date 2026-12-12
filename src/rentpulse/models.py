from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class Furnishing(StrEnum):
    FURNISHED = "furnished"
    UNFURNISHED = "unfurnished"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class Apartment:
    provider: str
    property_id: str
    plan_id: str
    unit_id: str
    number: str
    plan_name: str
    bedrooms: int
    furnishing: Furnishing
    base_rent_eur: Decimal | None = None

    @property
    def key(self) -> tuple[str, str, str]:
        return self.provider, self.property_id, self.unit_id
