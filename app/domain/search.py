"""Search matching. A pure function over one hotel, so any storage can apply or translate it."""

from dataclasses import dataclass
from decimal import Decimal

from app.domain.models import Hotel


@dataclass(frozen=True)
class SearchCriteria:
    """Every field is optional; the ones that are set must all hold."""

    city: str | None = None
    star_rating: int | None = None
    min_star_rating: int | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None


def matches_criteria(hotel: Hotel, criteria: SearchCriteria) -> bool:
    if criteria.city is not None and hotel.address.city.casefold() != criteria.city.casefold():
        return False
    if criteria.star_rating is not None and hotel.star_rating != criteria.star_rating:
        return False
    if criteria.min_star_rating is not None and hotel.star_rating < criteria.min_star_rating:
        return False
    # Price is compared with the lowest rate, the same number the API returns as price_from.
    if criteria.min_price is not None and hotel.lowest_rate < criteria.min_price:
        return False
    if criteria.max_price is not None and hotel.lowest_rate > criteria.max_price:
        return False
    return True
