import pytest
from fastapi.testclient import TestClient

from app.errors import AppError
from app.main import create_app


def assert_validation_error(response, field: str) -> dict:
    """Bad input is always a 400 in the shared error shape, naming the offending parameter."""
    assert response.status_code == 400
    assert set(response.json()) == {"error"}
    error = response.json()["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"] == "Invalid request parameters"
    matching = [detail for detail in error["details"] if detail["field"] == field]
    assert matching, f"no detail for {field!r} in {error['details']}"
    assert all(set(detail) == {"field", "issue"} and detail["issue"] for detail in error["details"])
    return matching[0]


# --- GET /hotels ---------------------------------------------------------------------------


def test_unknown_query_parameter_is_rejected_so_typos_fail_loudly(client):
    response = client.get("/hotels", params={"stars": 5})

    assert_validation_error(response, "stars")


@pytest.mark.parametrize("value", ["0", "6", "-1", "abc", "4.5"])
def test_star_rating_must_be_a_whole_number_from_1_to_5(client, value):
    assert_validation_error(client.get("/hotels", params={"star_rating": value}), "star_rating")


@pytest.mark.parametrize("value", ["0", "6", "abc"])
def test_min_star_rating_must_be_a_whole_number_from_1_to_5(client, value):
    assert_validation_error(client.get("/hotels", params={"min_star_rating": value}), "min_star_rating")


@pytest.mark.parametrize("name", ["min_price", "max_price"])
@pytest.mark.parametrize("value", ["-1", "cheap"])
def test_prices_must_be_numbers_of_zero_or_more(client, name, value):
    assert_validation_error(client.get("/hotels", params={name: value}), name)


def test_min_price_must_not_exceed_max_price(client):
    response = client.get("/hotels", params={"min_price": 300, "max_price": 100})

    detail = assert_validation_error(response, "max_price")
    assert detail["issue"] == "must not be less than min_price"


def test_equal_min_and_max_price_is_allowed(client):
    response = client.get("/hotels", params={"min_price": 199, "max_price": 199})

    assert response.status_code == 200


@pytest.mark.parametrize("value", ["0", "101", "-5", "many"])
def test_limit_must_be_from_1_to_100(client, value):
    assert_validation_error(client.get("/hotels", params={"limit": value}), "limit")


@pytest.mark.parametrize("value", ["-1", "start", "1000001", "9" * 400])
def test_offset_must_be_from_0_to_one_million(client, value):
    assert_validation_error(client.get("/hotels", params={"offset": value}), "offset")


def test_the_largest_offset_is_allowed(client):
    response = client.get("/hotels", params={"offset": 1_000_000})

    assert response.status_code == 200
    assert response.json()["data"] == []


@pytest.mark.parametrize("value", ["", "   "])
def test_city_must_not_be_empty(client, value):
    assert_validation_error(client.get("/hotels", params={"city": value}), "city")


def test_city_is_trimmed_before_matching(client):
    response = client.get("/hotels", params={"city": "  chicago "})

    assert response.json()["pagination"]["total"] == 4


def test_every_invalid_parameter_is_reported_at_once(client):
    response = client.get("/hotels", params={"star_rating": 9, "limit": 0})

    assert_validation_error(response, "star_rating")
    assert_validation_error(response, "limit")


# --- GET /hotels/{id}/rooms ----------------------------------------------------------------


def test_stay_dates_are_required(client):
    response = client.get("/hotels/hotel-01/rooms")

    assert_validation_error(response, "check_in")
    assert_validation_error(response, "check_out")


def test_check_out_alone_is_not_enough(client):
    response = client.get("/hotels/hotel-01/rooms", params={"check_out": "2026-07-12"})

    assert_validation_error(response, "check_in")


@pytest.mark.parametrize("check_out", ["2026-07-10", "2026-07-09"])
def test_check_out_must_be_after_check_in(client, check_out):
    response = client.get("/hotels/hotel-01/rooms", params={"check_in": "2026-07-10", "check_out": check_out})

    detail = assert_validation_error(response, "check_out")
    assert detail["issue"] == "must be after check_in"


@pytest.mark.parametrize(
    "value",
    [
        "2026-02-30",
        "10/07/2026",
        "tomorrow",
        "2026-07-10T12:00:00",
        "2026-07-10T00:00:00",  # a midnight datetime is still not a date
        "0",  # Unix timestamps must not be read as dates
        "1752105600",
        "20260710",
        "2026-7-10",
    ],
)
def test_dates_must_be_real_calendar_dates_in_iso_format(client, value):
    response = client.get("/hotels/hotel-01/rooms", params={"check_in": value, "check_out": "2026-07-12"})

    detail = assert_validation_error(response, "check_in")
    assert detail["issue"] == "must be a real date in YYYY-MM-DD format"


def test_check_out_is_held_to_the_same_date_format(client):
    response = client.get("/hotels/hotel-01/rooms", params={"check_in": "0", "check_out": "86400"})

    assert_validation_error(response, "check_in")
    assert_validation_error(response, "check_out")


def test_a_stay_longer_than_30_nights_is_rejected(client):
    response = client.get(
        "/hotels/hotel-01/rooms", params={"check_in": "2026-07-01", "check_out": "2026-08-01"}
    )

    detail = assert_validation_error(response, "check_out")
    assert detail["issue"] == "must be at most 30 nights after check_in"


def test_an_absurdly_long_stay_is_rejected_without_doing_the_work(client):
    response = client.get(
        "/hotels/hotel-01/rooms", params={"check_in": "0001-01-01", "check_out": "9999-12-31"}
    )

    assert_validation_error(response, "check_out")


def test_unknown_parameter_on_rooms_is_rejected(client):
    response = client.get(
        "/hotels/hotel-01/rooms",
        params={"check_in": "2026-07-10", "check_out": "2026-07-12", "guests": 2},
    )

    assert_validation_error(response, "guests")


def test_bad_dates_are_reported_before_the_hotel_is_looked_up(client):
    response = client.get("/hotels/hotel-99/rooms", params={"check_in": "nope", "check_out": "2026-07-12"})

    assert_validation_error(response, "check_in")


# --- Framework errors use the same shape ---------------------------------------------------


def test_unknown_route_is_not_found_in_the_shared_shape(client):
    response = client.get("/motels")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "ROUTE_NOT_FOUND", "message": "Not Found", "details": []}
    }


@pytest.mark.parametrize("path", ["/hotels", "/hotels/hotel-01", "/hotels/hotel-01/rooms"])
@pytest.mark.parametrize("method", ["post", "put", "delete"])
def test_wrong_method_is_rejected_in_the_shared_shape(client, method, path):
    response = getattr(client, method)(path)

    assert response.status_code == 405
    assert response.json() == {
        "error": {"code": "METHOD_NOT_ALLOWED", "message": "Method Not Allowed", "details": []}
    }


def test_unexpected_failure_is_a_500_that_does_not_leak_the_cause():
    class BrokenRepository:
        def search(self, criteria, limit, offset):
            raise RuntimeError("connection string: postgres://user:secret@db")

        def find_by_id(self, hotel_id):
            raise RuntimeError("connection string: postgres://user:secret@db")

    broken_client = TestClient(create_app(BrokenRepository()), raise_server_exceptions=False)

    response = broken_client.get("/hotels")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "INTERNAL_ERROR", "message": "Internal server error", "details": []}
    }
    assert "secret" not in response.text


def test_a_deliberate_500_is_logged_and_does_not_leak_its_message_either(caplog):
    class BrokenRepository:
        def search(self, criteria, limit, offset):
            raise AppError("replica db-7 refused: password=secret")

    broken_client = TestClient(create_app(BrokenRepository()), raise_server_exceptions=False)

    response = broken_client.get("/hotels")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "INTERNAL_ERROR", "message": "Internal server error", "details": []}
    }
    assert "secret" in caplog.text


def test_wrong_method_response_says_which_methods_are_allowed(client):
    response = client.post("/hotels")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET"

