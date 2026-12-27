def test_hotel_detail_returns_the_full_hotel_as_a_bare_object(client):
    response = client.get("/hotels/hotel-01")

    assert response.status_code == 200
    assert response.json() == {
        "id": "hotel-01",
        "name": "The Grand Luminary",
        "description": (
            "A luxury oasis in the heart of downtown, featuring panoramic city views, "
            "world-class dining, and a serene rooftop escape."
        ),
        "star_rating": 5,
        "overall_rating": 4.8,
        "review_count": 1240,
        "address": {
            "street": "789 Skyline Blvd",
            "city": "Chicago",
            "state": "IL",
            "zip_code": "60611",
            "country": "USA",
        },
        "contact": {"phone": "+1-312-555-0199", "email": "stay@grandluminary.com"},
        "amenities": ["pool", "free Wi-Fi", "fitness_center", "spa", "valet_parking", "pet_friendly"],
        "policies": {
            "check_in_time": "15:00",
            "check_out_time": "11:00",
            "cancellation": "Free cancellation up to 24 hours before check-in",
        },
    }


def test_hotel_detail_leaves_rooms_to_the_rooms_endpoint(client):
    response = client.get("/hotels/hotel-01")

    assert "rooms" not in response.json()


def test_hotel_detail_keeps_accented_text(client):
    response = client.get("/hotels/hotel-25")

    body = response.json()
    assert body["name"] == "Le Palace Lumière"
    assert body["address"]["state"] == "Île-de-France"


def test_unknown_hotel_is_not_found(client):
    response = client.get("/hotels/hotel-99")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "HOTEL_NOT_FOUND",
            "message": "No hotel with id 'hotel-99'",
            "details": [],
        }
    }


def test_hotel_detail_ignores_query_parameters_since_it_defines_none(client):
    # A cache-buster or a tracking tag on a shared link must not break the request.
    response = client.get("/hotels/hotel-01?_=1734970000&utm_source=newsletter")

    assert response.status_code == 200
    assert response.json()["id"] == "hotel-01"
