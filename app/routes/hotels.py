"""HTTP layer for hotels: query parameters in, JSON out. Rules live in app.domain."""

from datetime import date
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from app.data.hotel_repository import HotelRepository
from app.domain.availability import is_open_for, night_count, stay_total
from app.domain.models import (
    Address,
    BedType,
    Contact,
    Hotel,
    Policies,
    Room,
    StarRating,
    StayDates,
)
from app.domain.search import SearchCriteria
from app.errors import HotelNotFound


class SearchQuery(BaseModel):
    # Unknown parameters are rejected, so a typo such as "stars=5" cannot silently match everything.
    model_config = ConfigDict(extra="forbid")

    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)] | None = None
    star_rating: StarRating | None = None
    min_star_rating: StarRating | None = None
    min_price: Decimal | None = Field(default=None, ge=0)
    max_price: Decimal | None = Field(default=None, ge=0)
    limit: int = Field(default=20, ge=1, le=100)
    # Bounded so the echoed value always fits in a JSON number and a database integer.
    offset: int = Field(default=0, ge=0, le=1_000_000)

    @field_validator("max_price")
    @classmethod
    def _not_below_min_price(cls, max_price: Decimal | None, info: ValidationInfo) -> Decimal | None:
        min_price = info.data.get("min_price")
        if max_price is not None and min_price is not None and max_price < min_price:
            raise PydanticCustomError("price_range", "must not be less than min_price")
        return max_price

    def to_criteria(self) -> SearchCriteria:
        return SearchCriteria(**self.model_dump(exclude={"limit", "offset"}))


class HotelSummary(BaseModel):
    id: str
    name: str
    city: str
    country: str
    star_rating: int
    overall_rating: float
    review_count: int
    price_from: float

    @classmethod
    def from_hotel(cls, hotel: Hotel) -> "HotelSummary":
        return cls(
            id=hotel.id,
            name=hotel.name,
            city=hotel.address.city,
            country=hotel.address.country,
            star_rating=hotel.star_rating,
            overall_rating=hotel.overall_rating,
            review_count=hotel.review_count,
            price_from=float(hotel.lowest_rate),
        )


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int


class HotelSearchResponse(BaseModel):
    data: list[HotelSummary]
    pagination: Pagination


class HotelDetail(BaseModel):
    """Everything about a hotel except its rooms, which have their own endpoint."""

    id: str
    name: str
    description: str
    star_rating: int
    overall_rating: float
    review_count: int
    address: Address
    contact: Contact
    amenities: tuple[str, ...]
    policies: Policies

    @classmethod
    def from_hotel(cls, hotel: Hotel) -> "HotelDetail":
        return cls(**hotel.model_dump(exclude={"rooms"}))


class RoomOffer(BaseModel):
    """A room that is open for the whole stay. Availability dates are deliberately not exposed."""

    room_id: str
    type: str
    bed_type: BedType
    bed_count: int
    max_occupancy: int
    square_footage: int
    room_amenities: tuple[str, ...]
    price_per_night: float
    total_price: float

    @classmethod
    def from_room(cls, room: Room, stay: StayDates) -> "RoomOffer":
        return cls(**room.model_dump(exclude={"available_dates"}), total_price=stay_total(room, stay))


class RoomAvailabilityResponse(BaseModel):
    hotel_id: str
    check_in: date
    check_out: date
    nights: int
    data: list[RoomOffer]


def build_hotels_router(repository: HotelRepository) -> APIRouter:
    router = APIRouter(tags=["hotels"])

    @router.get("/hotels", summary="Search hotels")
    def search_hotels(query: Annotated[SearchQuery, Query()]) -> HotelSearchResponse:
        hotels, total = repository.search(query.to_criteria(), limit=query.limit, offset=query.offset)
        return HotelSearchResponse(
            data=[HotelSummary.from_hotel(hotel) for hotel in hotels],
            pagination=Pagination(total=total, limit=query.limit, offset=query.offset),
        )

    @router.get("/hotels/{hotel_id}", summary="Get hotel details")
    def get_hotel(hotel_id: str) -> HotelDetail:
        return HotelDetail.from_hotel(_require_hotel(hotel_id))

    @router.get("/hotels/{hotel_id}/rooms", summary="Get room availability and pricing")
    def get_hotel_rooms(hotel_id: str, stay: Annotated[StayDates, Query()]) -> RoomAvailabilityResponse:
        hotel = _require_hotel(hotel_id)
        return RoomAvailabilityResponse(
            hotel_id=hotel.id,
            check_in=stay.check_in,
            check_out=stay.check_out,
            nights=night_count(stay),
            data=[RoomOffer.from_room(room, stay) for room in hotel.rooms if is_open_for(room, stay)],
        )

    def _require_hotel(hotel_id: str) -> Hotel:
        hotel = repository.find_by_id(hotel_id)
        if hotel is None:
            raise HotelNotFound(hotel_id)
        return hotel

    return router
