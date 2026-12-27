"""Domain models. Field names match the seed data and the API, so nothing is mapped between them."""

import re
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

# The longest stay a caller may ask about. It bounds the work one request can cause.
MAX_STAY_NIGHTS = 30

_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _parse_iso_date(value: object) -> date:
    """Accept only YYYY-MM-DD. Pydantic alone would also read numbers as Unix timestamps."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, str) and _ISO_DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass  # right shape, but not a real day, such as 2026-02-30
    raise PydanticCustomError("iso_date", "must be a real date in YYYY-MM-DD format")


IsoDate = Annotated[date, BeforeValidator(_parse_iso_date)]

# Ids are used as URL path segments, so they must be non-empty and free of slashes.
Identifier = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]+$")]

StarRating = Annotated[int, Field(ge=1, le=5)]


class FrozenModel(BaseModel):
    """Immutable, and strict about unexpected fields so a malformed seed record is noticed."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class Address(FrozenModel):
    street: str
    city: str
    state: str
    zip_code: str
    country: str


class Contact(FrozenModel):
    phone: str
    email: str


class Policies(FrozenModel):
    check_in_time: str
    check_out_time: str
    cancellation: str


class BedType(StrEnum):
    """The bed sizes the data uses. A closed list, so a typo in the seed fails at startup."""

    QUEEN = "Queen"
    KING = "King"
    TWIN = "Twin"
    FULL = "Full"
    # The data lists Double apart from Full, so both are kept as given.
    DOUBLE = "Double"
    FUTON = "Futon"


class Room(FrozenModel):
    """A room type a hotel sells, not one physical room."""

    room_id: Identifier
    type: str
    bed_type: BedType
    bed_count: int = Field(gt=0)
    max_occupancy: int = Field(gt=0)
    square_footage: int = Field(gt=0)
    # Bounded so a price always fits in a JSON number: at most 99,999,999.99, with two decimal places.
    price_per_night: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    room_amenities: tuple[str, ...]
    available_dates: frozenset[IsoDate]


class Hotel(FrozenModel):
    id: Identifier
    name: str
    description: str
    star_rating: StarRating
    overall_rating: float = Field(ge=0, le=5)
    review_count: int = Field(ge=0)
    address: Address
    contact: Contact
    amenities: tuple[str, ...]
    policies: Policies
    rooms: tuple[Room, ...] = Field(min_length=1)

    @property
    def lowest_rate(self) -> Decimal:
        """The cheapest nightly rate among the hotel's rooms, whatever their availability."""
        return min(room.price_per_night for room in self.rooms)


class StayDates(FrozenModel):
    check_in: IsoDate
    check_out: IsoDate

    @field_validator("check_out")
    @classmethod
    def _after_check_in(cls, check_out: date, info: ValidationInfo) -> date:
        # check_in is missing from info.data when it failed its own validation.
        check_in = info.data.get("check_in")
        if check_in is None:
            return check_out
        if check_out <= check_in:
            raise PydanticCustomError("stay_order", "must be after check_in")
        if (check_out - check_in).days > MAX_STAY_NIGHTS:
            raise PydanticCustomError("stay_too_long", f"must be at most {MAX_STAY_NIGHTS} nights after check_in")
        return check_out
