"""Data access. The protocol is the seam: a database-backed class can replace the in-memory one."""

from collections.abc import Iterable
from typing import Protocol

from app.domain.models import Hotel
from app.domain.search import SearchCriteria, matches_criteria


class HotelRepository(Protocol):
    def search(self, criteria: SearchCriteria, limit: int, offset: int) -> tuple[list[Hotel], int]:
        """One page of matching hotels in a stable order, and the total number of matches."""
        ...

    def find_by_id(self, hotel_id: str) -> Hotel | None: ...


class InMemoryHotelRepository:
    def __init__(self, hotels: Iterable[Hotel]) -> None:
        self._hotels = sorted(hotels, key=lambda hotel: hotel.id)
        self._by_id = {hotel.id: hotel for hotel in self._hotels}

    def search(self, criteria: SearchCriteria, limit: int, offset: int) -> tuple[list[Hotel], int]:
        matches = [hotel for hotel in self._hotels if matches_criteria(hotel, criteria)]
        return matches[offset : offset + limit], len(matches)

    def find_by_id(self, hotel_id: str) -> Hotel | None:
        return self._by_id.get(hotel_id)
