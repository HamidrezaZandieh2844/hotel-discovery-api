"""Application wiring. `create_app` takes its repository, so tests can pass their own."""

from fastapi import FastAPI

from app.data.hotel_repository import HotelRepository, InMemoryHotelRepository
from app.data.seed import DEFAULT_SEED_PATH, load_hotels
from app.errors import register_error_handlers
from app.routes.hotels import build_hotels_router


def create_app(repository: HotelRepository) -> FastAPI:
    app = FastAPI(
        title="Hotel Discovery API",
        version="0.1.0",
        description="Search hotels, read hotel details, and check room availability and pricing.",
    )
    app.include_router(build_hotels_router(repository))
    register_error_handlers(app)
    return app


app = create_app(InMemoryHotelRepository(load_hotels(DEFAULT_SEED_PATH)))
