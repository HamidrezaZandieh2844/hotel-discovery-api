from app.data.hotel_repository import InMemoryHotelRepository
from app.data.seed import DEFAULT_SEED_PATH, load_hotels
from app.domain.search import SearchCriteria


def test_hotels_come_back_in_id_order_whatever_order_they_were_given_in():
    first_four = load_hotels(DEFAULT_SEED_PATH)[:4]
    shuffled = [first_four[2], first_four[0], first_four[3], first_four[1]]

    page, total = InMemoryHotelRepository(shuffled).search(SearchCriteria(), limit=3, offset=0)

    assert [hotel.id for hotel in page] == ["hotel-01", "hotel-02", "hotel-03"]
    assert total == 4
