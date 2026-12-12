from .models import Apartment


def is_one_bedroom(apartment: Apartment) -> bool:
    return apartment.bedrooms == 1
