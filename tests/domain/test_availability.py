from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.domain.availability import is_open_for, night_count, nights_of, stay_total
from app.domain.models import Room, StayDates


def make_room(price: str = "299.00", open_on: tuple[str, ...] = ()) -> Room:
    return Room(
        room_id="room-x",
        type="Deluxe King Room",
        bed_type="King",
        bed_count=1,
        max_occupancy=2,
        square_footage=450,
        price_per_night=Decimal(price),
        room_amenities=("city_view",),
        available_dates=frozenset(date.fromisoformat(day) for day in open_on),
    )


def stay(check_in: str, check_out: str) -> StayDates:
    return StayDates(check_in=date.fromisoformat(check_in), check_out=date.fromisoformat(check_out))


def test_nights_run_from_check_in_up_to_but_not_including_check_out():
    assert nights_of(stay("2026-07-10", "2026-07-13")) == [
        date(2026, 7, 10),
        date(2026, 7, 11),
        date(2026, 7, 12),
    ]


def test_one_night_stay_has_one_night():
    assert nights_of(stay("2026-07-10", "2026-07-11")) == [date(2026, 7, 10)]


def test_nights_cross_a_month_boundary():
    assert nights_of(stay("2026-07-31", "2026-08-02")) == [date(2026, 7, 31), date(2026, 8, 1)]


@pytest.mark.parametrize("check_out", ["2026-07-10", "2026-07-09"])
def test_stay_must_end_after_it_starts(check_out):
    with pytest.raises(ValidationError):
        stay("2026-07-10", check_out)


def test_night_count_is_the_days_between_check_in_and_check_out():
    assert night_count(stay("2026-07-10", "2026-07-13")) == 3
    assert night_count(stay("2026-07-31", "2026-08-02")) == 2


def test_a_stay_may_be_up_to_30_nights():
    assert night_count(stay("2026-07-01", "2026-07-31")) == 30


def test_a_stay_longer_than_30_nights_is_rejected():
    with pytest.raises(ValidationError):
        stay("2026-07-01", "2026-08-01")


@pytest.mark.parametrize("value", [0, 1752105600, "0", "1752105600", "2026-07-10T00:00:00", "20260710", "2026-7-10"])
def test_stay_dates_must_be_written_as_yyyy_mm_dd(value):
    with pytest.raises(ValidationError):
        StayDates(check_in=value, check_out="2026-07-12")


def test_stay_dates_accept_iso_strings():
    assert StayDates(check_in="2026-07-10", check_out="2026-07-12") == stay("2026-07-10", "2026-07-12")


def test_room_is_open_when_every_night_is_available():
    room = make_room(open_on=("2026-07-10", "2026-07-11", "2026-07-12"))

    assert is_open_for(room, stay("2026-07-10", "2026-07-13"))


def test_room_is_closed_when_one_night_is_missing():
    room = make_room(open_on=("2026-07-10", "2026-07-11"))

    assert not is_open_for(room, stay("2026-07-10", "2026-07-13"))


def test_check_out_day_itself_does_not_need_to_be_available():
    room = make_room(open_on=("2026-07-10", "2026-07-11"))

    assert is_open_for(room, stay("2026-07-10", "2026-07-12"))


def test_room_with_no_open_nights_is_closed():
    assert not is_open_for(make_room(), stay("2026-07-10", "2026-07-11"))


def test_total_is_rate_times_nights():
    room = make_room(price="299.00")

    assert stay_total(room, stay("2026-07-10", "2026-07-13")) == Decimal("897.00")


def test_total_is_exact_for_fractional_rates():
    # 0.1 * 3 is 0.30000000000000004 in binary floating point.
    room = make_room(price="0.10")

    assert stay_total(room, stay("2026-07-10", "2026-07-13")) == Decimal("0.30")
