"""Loads the hotel seed file once at startup and refuses to start on bad data."""

from collections import Counter
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.domain.models import Hotel

DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "hotels.json"

_hotels_adapter = TypeAdapter(tuple[Hotel, ...])


class SeedError(Exception):
    """The seed file is missing, malformed or inconsistent."""


def load_hotels(path: Path) -> tuple[Hotel, ...]:
    try:
        # Strict: a value of the wrong JSON type is refused, not converted.
        hotels = _hotels_adapter.validate_json(path.read_bytes(), strict=True)
    except (OSError, ValidationError) as error:
        raise SeedError(f"Cannot load hotels from {path}: {error}") from error

    _require_unique("hotel id", [hotel.id for hotel in hotels])
    _require_unique("room id", [room.room_id for hotel in hotels for room in hotel.rooms])
    return hotels


def _require_unique(label: str, values: list[str]) -> None:
    duplicates = sorted(value for value, count in Counter(values).items() if count > 1)
    if duplicates:
        raise SeedError(f"Duplicate {label}: {', '.join(duplicates)}")
