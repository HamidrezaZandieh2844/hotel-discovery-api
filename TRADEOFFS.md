# Assumptions and trade-offs

This file explains the choices behind the Hotel Discovery API: what I assumed where the
brief was open, what each choice costs, and what I left out on purpose.

## Assumptions

- **Search does not consider availability.** `GET /hotels` takes no dates, so the six
  hotels with no open nights still appear in results. The brief lists city, star rating
  and price as filters, and I kept search to that.
- **A room is available only if every night of the stay is open.** A stay from the 10th
  to the 13th needs the nights of the 10th, 11th and 12th. The check-out day is not
  needed. A room that is open for part of the stay is not returned.
- **Dates are not compared with today.** The mock data's availability is fixed in July
  2026. Rejecting past dates would make every availability query fail once that month
  has passed, so the API accepts any valid date.
- **Prices have no currency.** The data has none, and it mixes hotels in six countries.
  The API returns the numbers as given and does not claim a currency.
- **The price filter uses the hotel's lowest nightly rate.** That is the same number
  returned as `price_from`, so a hotel never appears in a price range that its displayed
  price is outside.
- **`star_rating` is an exact match**, and `min_star_rating` means that rating or higher.
  A bare field name means equality and a `min_` prefix means a range, as with price.
- **Amenity names are returned as stored.** The data mixes styles, such as `free Wi-Fi`
  next to `fitness_center`. I did not normalise them, and did not add an amenity filter,
  which would need that first.
- **A parameter given more than once uses its last value.** That is the framework's
  standard behaviour, and I did not add a rule against it.
- **Each endpoint validates the parameters it defines.** Search and rooms reject unknown
  parameters. Hotel detail defines none, so it ignores whatever it is sent.
- **The mock data has no room counts.** It only says whether a room type is open on a
  night, so availability is yes or no.

## Trade-offs

| Choice | Gain | Cost | Revisit when |
|---|---|---|---|
| Python, not the team's TypeScript | It is my daily language, so I can explain every line | Reviewers read a stack that is not their own | Joining the team; the contract and structure carry over |
| Data in memory, no database | Starts with one command and nothing to install | Search scans every hotel, and data changes need a restart | Data is written at runtime or grows past a few thousand hotels |
| `limit` and `offset` paging | Simple for clients and exact on fixed data | Would skip or repeat rows if data changed between pages | Hotels can change while clients page; then use cursors |
| Unknown query parameters rejected | A typo such as `stars=5` fails instead of returning everything | A client that sends an extra parameter gets a 400 | Clients need to pass tracking parameters through |
| Price filter on the lowest rate | The filter and `price_from` always agree | A budget of 250 to 350 misses a hotel whose 299 room would fit, if it also has a cheaper room | Search returns rooms, or guests filter by one room's price |
| Rooms left out of the hotel detail | Room data has one home and one shape | Two requests to show a hotel page with its rooms | Clients need both in one call |
| Every night must be open | A returned room can be booked as asked | Near misses are hidden | The product wants to suggest alternative dates |
| Stays capped at 30 nights | One request cannot ask the service to walk millions of nights | A longer stay gets a 400 instead of an empty list | Long-stay products need more; then raise the cap or check availability by range |
| Dates accepted only as `YYYY-MM-DD` | A Unix timestamp or a datetime sent by mistake fails loudly | Slightly stricter than the framework's default parsing | Clients need other date formats |
| Bed type is a closed list (`BedType`) | A typo or wrong case in the seed stops the service at startup, and the API docs list the six values | A new bed type needs a code change before its data loads. `Full` and `Double` are kept as two values because the data lists both | Hotels supply their own bed names; then make it free text again |
| No version in the paths | The paths are exactly the ones in the brief, and there is only one contract to serve | Adding `/v1` later is itself a breaking change for existing clients | A breaking change is needed; then mount the router under a version prefix, which is one argument, and keep the old paths until clients move |
| No service layer | Less code to read; routes call the rules and the repository directly | Orchestration lives in the route functions | A rule needs several repositories or a transaction |

## Errors

Every error has the same JSON shape:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid request parameters",
    "details": [{ "field": "check_out", "issue": "must be after check_in" }]
  }
}
```

| Status | Code | When | Why |
|---|---|---|---|
| 400 | `VALIDATION_ERROR` | A parameter is missing, malformed, out of range or unknown | The caller can fix the request, and `details` names each field. I replaced FastAPI's default 422 so there is one status for all bad input |
| 404 | `HOTEL_NOT_FOUND` | No hotel has that id | The resource does not exist. A hotel with no open rooms is not an error: it returns 200 with an empty list |
| 404 | `ROUTE_NOT_FOUND` | The path does not exist | Raised by the framework, reshaped so clients see one format |
| 405 | `METHOD_NOT_ALLOWED` | The path exists but not with that method | Raised by the framework, reshaped the same way. The `Allow` header is kept |
| 500 | `INTERNAL_ERROR` | Anything unexpected | The cause is logged and never returned to the caller |

## Left out on purpose

None of these is asked for by the brief:

- **Bookings and any other write.** The three endpoints are read-only.
- **A database.** The schema it would have is below.
- **Authentication, rate limiting and caching.**
- **Sorting options and amenity filters.**
- **Docker.** The service runs with four commands.
- **A dependency-injection container.** `create_app(repository)` takes one argument.

## Found in review

Code review of the first version found real bugs, all fixed test-first:

- **No limit on stay length.** I had removed a 30-night cap as unnecessary. A request
  from year 1 to year 9999 then took about two seconds and built lists of millions of
  dates. The cap is back, and the night count is now plain date arithmetic.
- **Lenient date parsing.** Pydantic's default read `check_in=0` as 1 January 1970 and
  accepted midnight datetimes. Dates are now parsed strictly as `YYYY-MM-DD`, in query
  parameters and in the seed file.
- **A seed loader more lenient than its promise to stop on bad data.** It now also
  rejects ids that are empty or contain a slash (they are used in URLs) and prices that
  do not fit ten digits with two decimals.
- **405 responses had lost their `Allow` header** when the error was reshaped.

One change I made and then took back. A review pointed out that a repeated parameter,
such as two `check_in` values, silently uses the last one. I added a check that rejected
repeats, then made the hotel detail endpoint reject every parameter for consistency. The
next two reviews found problems in exactly those additions: an ordering quirk between
the two kinds of error, and harmless cache-busters and tracking tags breaking the detail
endpoint. Each fix was producing the next finding, for a case the brief does not ask
about, so I removed both checks. The behaviour is now the framework's default and is
stated under Assumptions above.

## Known gaps

- **The generated docs page still lists FastAPI's default 422 response** for validation
  errors, although the API returns 400, and it does not list the 400 and 404 responses.
  The behaviour is tested and the errors are documented in the README; the generated
  page is not corrected.
- **No structured logging or metrics.** Unexpected errors are logged with a stack trace,
  and nothing else is.
- **The seed file is found relative to the source tree.** Started from the project
  folder, as the README shows, the service always finds it. A copy installed with a
  plain `pip install .` and started from another folder would not, because the install
  copies the code without `data/hotels.json`.
- **`HEAD` requests return 405.** Only `GET` is routed; FastAPI does not add `HEAD`
  for `GET` routes on its own.

## If the data moved to a database

Only the repository would change. The nested JSON becomes five tables:

```sql
CREATE TABLE hotels (
    id             TEXT PRIMARY KEY,
    name           TEXT NOT NULL,
    description    TEXT NOT NULL,
    star_rating    SMALLINT NOT NULL CHECK (star_rating BETWEEN 1 AND 5),
    overall_rating NUMERIC(2,1) NOT NULL,
    review_count   INTEGER NOT NULL,
    -- address, contact and policies: one per hotel, so they stay on the row
    street TEXT, city TEXT NOT NULL, state TEXT, zip_code TEXT, country TEXT NOT NULL,
    phone TEXT, email TEXT,
    check_in_time TIME, check_out_time TIME, cancellation_policy TEXT
);

CREATE TABLE hotel_amenities (
    hotel_id TEXT REFERENCES hotels(id),
    amenity  TEXT,
    PRIMARY KEY (hotel_id, amenity)
);

CREATE TABLE rooms (
    id              TEXT PRIMARY KEY,
    hotel_id        TEXT NOT NULL REFERENCES hotels(id),
    type            TEXT NOT NULL,
    bed_type        TEXT NOT NULL,
    bed_count       SMALLINT NOT NULL,
    max_occupancy   SMALLINT NOT NULL,
    square_footage  INTEGER NOT NULL,
    price_per_night NUMERIC(10,2) NOT NULL
);

CREATE TABLE room_amenities (
    room_id TEXT REFERENCES rooms(id),
    amenity TEXT,
    PRIMARY KEY (room_id, amenity)
);

CREATE TABLE room_availability (
    room_id TEXT REFERENCES rooms(id),
    night   DATE,
    PRIMARY KEY (room_id, night)      -- one row per open night
);
```

Hotels to rooms is one-to-many: a room belongs to one hotel, and its price, size and
amenities are that hotel's alone, so there is no junction table. Type names such as
"Standard Queen" repeat across hotels, but nothing else about those rooms is shared.

## If bookings were added

Two things change, and they are the interesting part of a real system.

**Availability becomes a count.** One row per room type per night holds `total`, `sold`
and `blocked`, and the rooms left are `total - sold - blocked`. A booking is one database
transaction that adds one to `sold` for every night of the stay, only where a room is
left:

```sql
UPDATE room_inventory
SET sold = sold + 1
WHERE room_id = $1 AND night >= $2 AND night < $3
  AND sold + blocked < total;
-- if fewer rows were updated than the stay has nights, roll back and return 409
```

Two guests racing for the last room resolve to one winner, because the second update
finds no room left.

**ACID stops at the database.** Payment is another service and cannot join that
transaction. The booking is saved as pending, payment is called with an idempotency key
and retried, and a failure releases the nights with a compensating update. That is
eventual consistency across services, with ACID only inside the inventory transaction.
