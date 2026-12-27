"""Availability and pricing rules. Pure functions: no HTTP, no storage."""

from datetime import date, timedelta
from decimal import Decimal

from app.domain.models import Room, StayDates


def night_count(stay: StayDates) -> int:
    return (stay.check_out - stay.check_in).days


def nights_of(stay: StayDates) -> list[date]:
    """The nights slept: check-in up to, but not including, check-out."""
    return [stay.check_in + timedelta(days=offset) for offset in range(night_count(stay))]


def is_open_for(room: Room, stay: StayDates) -> bool:
    """A room can be booked for a stay only if every night of it is available."""
    return room.available_dates.issuperset(nights_of(stay))


def stay_total(room: Room, stay: StayDates) -> Decimal:
    return room.price_per_night * night_count(stay)
