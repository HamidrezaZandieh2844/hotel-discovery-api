# Hotel Discovery API

A small read-only REST API for finding hotels, reading a hotel's details, and checking
which rooms are open for a stay and what they cost. It is backed by the 40 hotels of the
provided mock dataset.

| Endpoint | Purpose |
|---|---|
| `GET /hotels` | Search hotels with filters and paging |
| `GET /hotels/{id}` | Full details of one hotel |
| `GET /hotels/{id}/rooms?check_in=…&check_out=…` | Rooms open for every night of the stay, with prices |

## Run locally

You need Python 3.11 or later and nothing else: no database and no other services.
Check with `python3 --version` (`py --version` on Windows).

**macOS and Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app
```

**Windows**

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app
```

Stop the server with Ctrl+C. These steps were tested from a fresh clone on macOS; the
Linux and Windows steps are the standard equivalents and have not been run.

To restart automatically while editing the code, add `--reload --reload-dir app`. A bare
`--reload` also works, but it watches every Python file under the project folder, `.venv`
included, which keeps a noticeable share of a CPU core busy while the server is idle.

If something goes wrong:

| Symptom | Cause and fix |
|---|---|
| `python3 --version` prints less than 3.11 | Use a newer interpreter by name in the first command, for example `python3.12 -m venv .venv` |
| Install fails with `File "setup.py" or "setup.cfg" not found` | The environment was made with an older Python. Delete `.venv` and create it again with 3.11 or later |
| `python3 -m venv` fails on Debian or Ubuntu | Install the venv module first: `sudo apt install python3-venv` |
| PowerShell refuses to run the activate script | Run `Set-ExecutionPolicy -Scope Process RemoteSigned` in that window, or use Command Prompt |
| `Address already in use` | Port 8000 is taken; add `--port 8001` to the last command |
| The service cannot find `data/hotels.json` | Start it from the project folder, as shown. The data file is read from the source tree, so use the editable install (`-e`) to run it from anywhere else |

The API is then at `http://localhost:8000`, with interactive documentation at
`http://localhost:8000/docs`. Some requests to try:

```bash
curl "localhost:8000/hotels?city=chicago&min_star_rating=4"
curl "localhost:8000/hotels/hotel-01"
curl "localhost:8000/hotels/hotel-01/rooms?check_in=2026-07-10&check_out=2026-07-13"
```

The mock data only has availability for 10 to 14 July 2026, so use dates in that range
to see rooms. In PowerShell, write `curl.exe` instead of `curl`, or use the `/docs` page.

A Postman collection with 27 requests, covering each endpoint and its error cases, is in
`docs/hotel-discovery-api.postman_collection.json`. Import it into Postman with the
service running; every request carries its own checks, so the Collection Runner verifies
them all.

### Query parameters

`GET /hotels`

| Parameter | Rule |
|---|---|
| `city` | Exact city name, ignoring case |
| `star_rating` | Exactly this rating, 1 to 5 |
| `min_star_rating` | This rating or higher, 1 to 5 |
| `min_price`, `max_price` | Compared with the hotel's lowest nightly rate, returned as `price_from` |
| `limit` | Page size, 1 to 100, default 20 |
| `offset` | Hotels to skip, 0 to 1,000,000, default 0 |

`GET /hotels/{id}/rooms`

| Parameter | Rule |
|---|---|
| `check_in`, `check_out` | Required, strictly `YYYY-MM-DD`. `check_out` must be after `check_in`, and at most 30 nights after it |

Filters combine with AND. On these two endpoints an unknown parameter is rejected, so a
typo such as `stars=5` cannot silently return every hotel. `GET /hotels/{id}` defines no
query parameters and ignores any it is sent.

### Errors

Every error uses one JSON shape, with a stable `code` to branch on:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request parameters",
    "details": [{ "field": "check_out", "issue": "must be after check_in" }]
  }
}
```

| Status | `code` | When |
|---|---|---|
| 400 | `VALIDATION_ERROR` | A parameter is missing, malformed, out of range or unknown |
| 404 | `HOTEL_NOT_FOUND` | No hotel has that id |
| 404 | `ROUTE_NOT_FOUND` | The path does not exist |
| 405 | `METHOD_NOT_ALLOWED` | The path exists, but not with that method |
| 500 | `INTERNAL_ERROR` | Unexpected failure; the cause is logged, not returned |

## Tests

With the environment active, from the project folder:

```bash
python -m pytest
```

There are 151 tests, which run in well under a second:

- **`tests/domain/`** are unit tests for the business rules: the nights of a stay, room
  availability, stay totals and search matching. They use plain values, with no HTTP and
  no files.
- **`tests/api/`** call the real application in process, over the real seed data, and
  check each endpoint's responses, validation and error shape.
- **`tests/test_seed.py`** checks that the seed file loads into 40 hotels and 42 rooms,
  and that a malformed file stops the application from starting. That covers missing fields,
  duplicate ids, ids that could not appear in a URL, dates not written as `YYYY-MM-DD`,
  prices outside a sensible range, and bed types outside the known list.

The domain rules were written test-first.

## Architecture

The code has three kinds of module, split where the reasons to change differ:

```
app/
  main.py                   create_app(repository): wiring
  errors.py                 the single error shape, its codes and its handlers
  routes/hotels.py          HTTP: query models, response models, three handlers
  domain/
    models.py               Hotel, Room, BedType, StayDates
    search.py               matches_criteria()
    availability.py         nights_of(), is_open_for(), stay_total()
  data/
    seed.py                 load and validate data/hotels.json at startup
    hotel_repository.py     HotelRepository protocol and its in-memory implementation
data/hotels.json            the mock dataset
docs/                       the design document (PDF) and a Postman collection
```

- **Routes** handle HTTP only: they validate input, call the repository and the domain
  rules, and shape the response.
- **Domain rules** are pure functions with no knowledge of HTTP or storage, which is why
  they are easy to test.
- **The repository** is the one seam for data access. Routes depend on the
  `HotelRepository` protocol, so a database-backed implementation can replace the
  in-memory one without touching routes or rules. `create_app(repository)` receives it as
  an argument, which is also how the tests inject a failing repository.

There is no service layer, because it would only forward calls, and no database, because
the data is read-only and small. `TRADEOFFS.md` explains these choices and what would
change them.

The design I worked from is in `docs/hotel-discovery-api-design.pdf`: an overview, the
high-level design, the API contract, the data model, and the trade-offs with the test
plan. It was written before the code and updated as decisions changed.

## Data modeling

- **A hotel owns its rooms**, and a room belongs to exactly one hotel. Address, contact
  and policies are value objects on the hotel.
- **A room is a room type** the hotel sells, such as "Deluxe King Room", not one physical
  room. The mock data gives each a nightly rate and a list of the nights it is open.
- **Open nights are held as a set of dates**, so checking a night is a constant-time
  lookup. A room is offered for a stay only if every night from check-in up to, but not
  including, check-out is in that set.
- **Prices are `Decimal` inside** the service, so totals are exact, and JSON numbers in
  responses.
- **Models are immutable.** The data is loaded and validated once at startup, and no
  request can change what another request reads.

`TRADEOFFS.md` includes the relational schema this would become in a database.

## AI tools

I used Claude Code (Anthropic) throughout, and worked design-first:

- **Design.** Claude Code read the brief and the mock data and drafted a design: the API
  contract, the data model, the module structure and a test plan. I reviewed it over
  several rounds and made the decisions, including using Python, filtering price on the
  lowest rate, adding `min_star_rating`, keeping rooms out of the hotel detail, and
  leaving a database out. The result is the design document in `docs/`.
- **Seed data.** Claude Code extracted the JSON from the provided PDF with a one-off
  script and checked the result (40 hotels, 42 rooms, accented names intact).
- **Code and tests.** Claude Code wrote the code test-first from that design: tests,
  a failing run, the implementation, then a passing run, one piece at a time.
- **Review.** I ran several review passes with Claude Code over the finished code and
  decided which findings to act on. `TRADEOFFS.md` lists what changed as a result.
- **Documentation.** Claude Code drafted this README and `TRADEOFFS.md` from the design.
