from decimal import Decimal

from app.domain.models import Address, Contact, Hotel, Policies, Room
from app.domain.search import SearchCriteria, matches_criteria


def make_hotel(city: str = "Chicago", star_rating: int = 5, rates: tuple[str, ...] = ("299", "199")) -> Hotel:
    return Hotel(
        id="hotel-x",
        name="The Grand Luminary",
        description="A test hotel.",
        star_rating=star_rating,
        overall_rating=4.8,
        review_count=10,
        address=Address(street="1 Main St", city=city, state="IL", zip_code="60611", country="USA"),
        contact=Contact(phone="+1-312-555-0199", email="stay@example.com"),
        amenities=("pool",),
        policies=Policies(check_in_time="15:00", check_out_time="11:00", cancellation="Flexible"),
        rooms=tuple(
            Room(
                room_id=f"room-{index}",
                type="Standard Queen",
                bed_type="Queen",
                bed_count=1,
                max_occupancy=2,
                square_footage=300,
                price_per_night=Decimal(rate),
                room_amenities=(),
                available_dates=frozenset(),
            )
            for index, rate in enumerate(rates)
        ),
    )


def test_empty_criteria_match_every_hotel():
    assert matches_criteria(make_hotel(), SearchCriteria())


def test_city_matches_whatever_the_case():
    hotel = make_hotel(city="New York")

    assert matches_criteria(hotel, SearchCriteria(city="new york"))
    assert matches_criteria(hotel, SearchCriteria(city="NEW YORK"))


def test_city_must_match_the_whole_name():
    hotel = make_hotel(city="New York")

    assert not matches_criteria(hotel, SearchCriteria(city="New"))
    assert not matches_criteria(hotel, SearchCriteria(city="York"))


def test_star_rating_is_an_exact_match():
    hotel = make_hotel(star_rating=4)

    assert matches_criteria(hotel, SearchCriteria(star_rating=4))
    assert not matches_criteria(hotel, SearchCriteria(star_rating=3))
    assert not matches_criteria(hotel, SearchCriteria(star_rating=5))


def test_min_star_rating_means_that_rating_or_higher():
    hotel = make_hotel(star_rating=4)

    assert matches_criteria(hotel, SearchCriteria(min_star_rating=3))
    assert matches_criteria(hotel, SearchCriteria(min_star_rating=4))
    assert not matches_criteria(hotel, SearchCriteria(min_star_rating=5))


def test_price_range_is_compared_with_the_lowest_rate():
    hotel = make_hotel(rates=("299", "199"))

    assert matches_criteria(hotel, SearchCriteria(min_price=Decimal("150"), max_price=Decimal("250")))
    # The 299 room is inside this range, but the hotel's lowest rate, 199, is not.
    assert not matches_criteria(hotel, SearchCriteria(min_price=Decimal("250"), max_price=Decimal("350")))


def test_lowest_rate_does_not_depend_on_the_order_of_the_rooms():
    assert make_hotel(rates=("199", "299")).lowest_rate == Decimal("199")
    assert make_hotel(rates=("299", "199")).lowest_rate == Decimal("199")


def test_price_bounds_are_inclusive():
    hotel = make_hotel(rates=("199",))

    assert matches_criteria(hotel, SearchCriteria(min_price=Decimal("199")))
    assert matches_criteria(hotel, SearchCriteria(max_price=Decimal("199")))
    assert not matches_criteria(hotel, SearchCriteria(min_price=Decimal("199.01")))
    assert not matches_criteria(hotel, SearchCriteria(max_price=Decimal("198.99")))


def test_all_criteria_must_hold_together():
    hotel = make_hotel(city="Chicago", star_rating=5)

    assert matches_criteria(hotel, SearchCriteria(city="chicago", star_rating=5))
    assert not matches_criteria(hotel, SearchCriteria(city="chicago", star_rating=4))
    assert not matches_criteria(hotel, SearchCriteria(city="austin", star_rating=5))
