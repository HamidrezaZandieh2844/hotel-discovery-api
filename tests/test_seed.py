import json
from datetime import date
from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.data.seed import DEFAULT_SEED_PATH, SeedError, load_hotels
from app.domain.models import BedType


def test_seed_loads_every_hotel_and_room():
    hotels = load_hotels(DEFAULT_SEED_PATH)

    assert len(hotels) == 40
    assert sum(len(hotel.rooms) for hotel in hotels) == 42


def test_seed_values_are_typed():
    hotels = {hotel.id: hotel for hotel in load_hotels(DEFAULT_SEED_PATH)}

    room = hotels["hotel-01"].rooms[0]
    assert room.price_per_night == Decimal("299")
    assert room.available_dates == {date(2026, 7, 10), date(2026, 7, 11), date(2026, 7, 12)}


def test_seed_bed_types_are_the_known_list():
    hotels = load_hotels(DEFAULT_SEED_PATH)

    seen = {room.bed_type for hotel in hotels for room in hotel.rooms}
    assert seen == set(BedType)
    assert BedType.KING == "King"


def test_seed_keeps_non_ascii_text():
    hotels = {hotel.id: hotel for hotel in load_hotels(DEFAULT_SEED_PATH)}

    assert hotels["hotel-25"].name == "Le Palace Lumière"
    assert hotels["hotel-25"].address.state == "Île-de-France"


def test_loaded_hotels_cannot_be_changed():
    hotel = load_hotels(DEFAULT_SEED_PATH)[0]

    with pytest.raises(ValidationError):
        hotel.name = "changed"


def write_changed_seed(tmp_path, mutate):
    """Copy the real seed, apply one change to it and return the path of the copy."""
    records = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    mutate(records)
    changed = tmp_path / "hotels.json"
    changed.write_text(json.dumps(records), encoding="utf-8")
    return changed


def set_hotel_id(value):
    def mutate(records):
        records[0]["id"] = value

    return mutate


def set_room_field(field, value):
    def mutate(records):
        records[0]["rooms"][0][field] = value

    return mutate


@pytest.mark.parametrize(
    "mutate",
    [
        pytest.param(lambda records: records[3].pop("name"), id="missing-field"),
        pytest.param(set_room_field("available_dates", [1783641600]), id="date-as-unix-timestamp"),
        pytest.param(set_room_field("available_dates", ["2026-07-10T00:00:00"]), id="date-as-datetime"),
        pytest.param(set_room_field("available_dates", ["2026-02-30"]), id="date-that-does-not-exist"),
        pytest.param(set_hotel_id(""), id="empty-hotel-id"),
        pytest.param(set_hotel_id("a/b"), id="hotel-id-with-a-slash"),
        pytest.param(set_room_field("room_id", ""), id="empty-room-id"),
        pytest.param(set_room_field("room_id", "a/b"), id="room-id-with-a-slash"),
        pytest.param(set_room_field("price_per_night", "1e400"), id="price-beyond-any-real-amount"),
        pytest.param(set_room_field("price_per_night", 199.999), id="price-with-fractions-of-a-cent"),
        pytest.param(set_room_field("price_per_night", -1), id="negative-price"),
        pytest.param(lambda records: records[0].update(star_rating=True), id="true-where-a-number-belongs"),
        pytest.param(lambda records: records[0].update(review_count="1240"), id="number-written-as-text"),
        pytest.param(lambda records: records[0].update(rooms=[]), id="hotel-without-rooms"),
        pytest.param(set_room_field("bed_type", "Sofa bed"), id="bed-type-outside-the-known-list"),
        pytest.param(set_room_field("bed_type", "king"), id="bed-type-in-the-wrong-case"),
    ],
)
def test_bad_records_stop_loading(tmp_path, mutate):
    with pytest.raises(SeedError):
        load_hotels(write_changed_seed(tmp_path, mutate))


def copy_first_hotel_id(records):
    records[1]["id"] = records[0]["id"]


def copy_first_room_id(records):
    records[1]["rooms"][0]["room_id"] = records[0]["rooms"][0]["room_id"]


@pytest.mark.parametrize("mutate", [copy_first_hotel_id, copy_first_room_id])
def test_an_id_used_twice_stops_loading(tmp_path, mutate):
    with pytest.raises(SeedError, match="Duplicate"):
        load_hotels(write_changed_seed(tmp_path, mutate))
