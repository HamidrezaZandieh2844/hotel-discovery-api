import pytest


def ids(response) -> list[str]:
    return [hotel["id"] for hotel in response.json()["data"]]


def test_search_without_filters_returns_the_first_page_of_all_hotels(client):
    response = client.get("/hotels")

    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) == 20
    assert body["pagination"] == {"total": 40, "limit": 20, "offset": 0}


def test_search_results_are_ordered_by_id(client):
    response = client.get("/hotels", params={"limit": 100})

    assert ids(response) == [f"hotel-{number:02d}" for number in range(1, 41)]


def test_hotel_summary_shape(client):
    response = client.get("/hotels", params={"city": "chicago", "star_rating": 5})

    assert response.json()["data"] == [
        {
            "id": "hotel-01",
            "name": "The Grand Luminary",
            "city": "Chicago",
            "country": "USA",
            "star_rating": 5,
            "overall_rating": 4.8,
            "review_count": 1240,
            "price_from": 199,
        }
    ]


def test_filter_by_city_ignores_case(client):
    response = client.get("/hotels", params={"city": "chicago"})

    assert ids(response) == ["hotel-01", "hotel-02", "hotel-03", "hotel-04"]
    assert response.json()["pagination"]["total"] == 4


def test_filter_by_city_with_a_space_in_its_name(client):
    response = client.get("/hotels", params={"city": "new york"})

    assert ids(response) == ["hotel-13", "hotel-14", "hotel-15", "hotel-16"]


def test_unknown_city_returns_an_empty_list_not_an_error(client):
    response = client.get("/hotels", params={"city": "Atlantis"})

    assert response.status_code == 200
    assert response.json() == {"data": [], "pagination": {"total": 0, "limit": 20, "offset": 0}}


def test_filter_by_exact_star_rating(client):
    response = client.get("/hotels", params={"star_rating": 5, "limit": 100})

    assert response.json()["pagination"]["total"] == 10
    assert all(hotel["star_rating"] == 5 for hotel in response.json()["data"])


def test_filter_by_minimum_star_rating(client):
    response = client.get("/hotels", params={"min_star_rating": 4, "limit": 100})

    assert response.json()["pagination"]["total"] == 22
    assert all(hotel["star_rating"] >= 4 for hotel in response.json()["data"])


def test_filter_by_minimum_price(client):
    response = client.get("/hotels", params={"min_price": 400, "limit": 100})

    assert response.json()["pagination"]["total"] == 7
    assert all(hotel["price_from"] >= 400 for hotel in response.json()["data"])


def test_filter_by_maximum_price_with_paging(client):
    response = client.get("/hotels", params={"max_price": 85, "limit": 2})

    body = response.json()
    assert len(body["data"]) == 2
    assert body["pagination"] == {"total": 4, "limit": 2, "offset": 0}


def test_price_filter_uses_the_lowest_rate_so_it_agrees_with_price_from(client):
    # hotel-01 has a 299 room, but its lowest rate is 199.
    response = client.get("/hotels", params={"city": "chicago", "min_price": 250})

    assert response.json()["data"] == []


def test_filters_combine_with_and(client):
    response = client.get("/hotels", params={"city": "Paris", "star_rating": 5})

    assert ids(response) == ["hotel-25"]


def test_second_page_continues_where_the_first_ended(client):
    first = client.get("/hotels", params={"limit": 3})
    second = client.get("/hotels", params={"limit": 3, "offset": 3})

    assert ids(first) == ["hotel-01", "hotel-02", "hotel-03"]
    assert ids(second) == ["hotel-04", "hotel-05", "hotel-06"]


def test_offset_past_the_end_returns_an_empty_page_with_the_total(client):
    response = client.get("/hotels", params={"offset": 100})

    assert response.status_code == 200
    assert response.json() == {"data": [], "pagination": {"total": 40, "limit": 20, "offset": 100}}


def test_prices_are_json_numbers_not_strings(client):
    response = client.get("/hotels", params={"limit": 100})

    assert all(type(hotel["price_from"]) in (int, float) for hotel in response.json()["data"])


@pytest.mark.parametrize(
    "params",
    [{"star_rating": 1}, {"min_star_rating": 1}, {"min_price": 0}, {"limit": 1}],
)
def test_the_lowest_allowed_value_of_each_parameter_is_accepted(client, params):
    assert client.get("/hotels", params=params).status_code == 200


def test_a_maximum_price_of_zero_matches_nothing(client):
    response = client.get("/hotels", params={"max_price": 0})

    assert response.status_code == 200
    assert response.json()["pagination"]["total"] == 0


def test_a_limit_of_one_returns_one_hotel(client):
    assert ids(client.get("/hotels", params={"limit": 1})) == ["hotel-01"]


def test_a_repeated_parameter_uses_its_last_value(client):
    assert len(ids(client.get("/hotels?limit=1&limit=2"))) == 2


def test_price_from_is_the_lowest_rate_even_when_the_cheapest_room_is_listed_first(client):
    hotels = {hotel["id"]: hotel for hotel in client.get("/hotels", params={"limit": 100}).json()["data"]}

    assert hotels["hotel-05"]["price_from"] == 145
