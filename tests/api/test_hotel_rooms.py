def rooms(client, hotel_id: str, check_in: str, check_out: str):
    return client.get(f"/hotels/{hotel_id}/rooms", params={"check_in": check_in, "check_out": check_out})


def test_rooms_open_for_the_whole_stay_are_returned_with_prices(client):
    response = rooms(client, "hotel-01", "2026-07-10", "2026-07-13")

    assert response.status_code == 200
    assert response.json() == {
        "hotel_id": "hotel-01",
        "check_in": "2026-07-10",
        "check_out": "2026-07-13",
        "nights": 3,
        "data": [
            {
                "room_id": "room-01a",
                "type": "Deluxe King Room",
                "bed_type": "King",
                "bed_count": 1,
                "max_occupancy": 2,
                "square_footage": 450,
                "room_amenities": ["city_view", "mini_bar"],
                "price_per_night": 299,
                "total_price": 897,
            }
        ],
    }


def test_both_rooms_are_returned_when_both_are_open(client):
    # room-01b is open on the 10th and 11th, so it fits a stay that leaves on the 12th.
    response = rooms(client, "hotel-01", "2026-07-10", "2026-07-12")

    body = response.json()
    assert [room["room_id"] for room in body["data"]] == ["room-01a", "room-01b"]
    assert [room["total_price"] for room in body["data"]] == [598, 398]
    assert body["nights"] == 2


def test_a_room_closed_on_one_night_of_the_stay_is_left_out(client):
    # At hotel-05 the suite opens on the 13th, one night into this stay.
    response = rooms(client, "hotel-05", "2026-07-12", "2026-07-14")

    body = response.json()
    assert [room["type"] for room in body["data"]] == ["Standard Queen"]
    assert body["data"][0]["total_price"] == 290


def test_hotel_with_no_open_nights_returns_an_empty_list_not_an_error(client):
    response = rooms(client, "hotel-04", "2026-07-10", "2026-07-11")

    assert response.status_code == 200
    assert response.json()["data"] == []


def test_dates_outside_the_available_range_return_an_empty_list(client):
    response = rooms(client, "hotel-01", "2027-01-10", "2027-01-12")

    assert response.status_code == 200
    assert response.json()["data"] == []


def test_the_longest_allowed_stay_is_30_nights(client):
    response = rooms(client, "hotel-01", "2026-07-01", "2026-07-31")

    assert response.status_code == 200
    assert response.json()["nights"] == 30
    assert response.json()["data"] == []


def test_rooms_do_not_expose_how_availability_is_stored(client):
    response = rooms(client, "hotel-01", "2026-07-10", "2026-07-12")

    assert all("available_dates" not in room for room in response.json()["data"])


def test_room_prices_are_json_numbers_not_strings(client):
    response = rooms(client, "hotel-01", "2026-07-10", "2026-07-12")

    for room in response.json()["data"]:
        assert type(room["price_per_night"]) in (int, float)
        assert type(room["total_price"]) in (int, float)


def test_rooms_of_an_unknown_hotel_are_not_found(client):
    response = rooms(client, "hotel-99", "2026-07-10", "2026-07-12")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "HOTEL_NOT_FOUND"
