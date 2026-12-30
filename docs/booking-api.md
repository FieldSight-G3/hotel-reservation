# Booking API contract (#11, #12)

What the booking page (`/book`) sends and expects back. The page is built and tested against this
contract with a mocked API, so the backend only has to match it. It follows the conventions in
`docs/after-booking-api.md` and wraps the availability service on `feature/reservation-model`
(`room_type_options`, `free_rooms`, `stay_price`).

## Conventions

- Session cookie sign-in. Unsafe methods send the `X-CSRFToken` header.
- Dates are `YYYY-MM-DD`, calendar dates at the hotel. Timestamps are ISO 8601 with a time zone.
- Money is a decimal string with two places, for example `"540.00"`. Never a float.
- Errors use one shape:

```json
{ "error": { "code": "room_unavailable", "message": "That room type was just booked for your dates." } }
```

## Stay rules

The same rules as `validate_stay` in `backend/apps/modifications/policy.py` (#24), so booking and
changing a stay agree. The server checks them and returns `validation_error` (400) with a message
when one fails. The page checks them too, so a guest rarely sees the server's message.

- `check_in` is today at the hotel or later.
- `check_out` is after `check_in`. There is no longest stay.
- `guests` is at least 1, and at most the room type's `max_guests` (`capacity_exceeded`
  otherwise). The page's guest picker stops at 10; that is not a server rule.

## `GET /api/availability/?check_in=&check_out=&guests=` (#11, #12)

Open to anyone, signed in or not (`AllowAny`). Every room type for the stay, one object each,
cheapest first:

| Field | Type | Notes |
|---|---|---|
| `room_type_id` | number | |
| `room_type_name` | string | |
| `description` | string | May be empty. |
| `max_guests` | number | The room type's capacity. |
| `nightly_price` | money | |
| `amenities` | string[] | Amenity names, A to Z. |
| `available` | boolean | The room type fits the guest count and has a free room for every night. |
| `total` | money or null | `stay_price` for the stay. Null when not available. |

A room type that can't fit the guest count comes back with `available: false`, not an error, so
the guest still sees what exists.

Holds whose 15 minutes have run out are released (set to `expired`) before the search, so an
abandoned checkout never hides a free room. Built in `backend/apps/booking/views.py`.

| Error | HTTP | When |
|---|---|---|
| `validation_error` | 400 | Missing or bad dates or guest count. |

The price, amenity and availability filters (#11) run in the page over this answer, so the endpoint
takes no filter parameters.

The room detail page (`/rooms/:id`, #11) loads the room type from `GET /api/room-types/{id}/`, open
to anyone. Once the URL has a valid stay, it also calls this endpoint and picks its room type out of
the answer.

## `POST /api/reservations/` (#12)

Signed in only. Creates a 15-minute hold. Body:

```json
{ "room_type_id": 3, "check_in": "2027-01-05", "check_out": "2027-01-08", "guests": 2 }
```

Built in `backend/apps/booking/holds.py` (`create_hold`). The server releases expired holds,
then tries each free room of the type (`free_rooms`, by room number) and saves a `held`
reservation priced on the server (`stay_price`) with `hold_expires_at` 15 minutes ahead. The
database's no-overlap constraint has the last word: if another guest took that room a moment
earlier, the insert is refused and the next free room is tried. Only when none is left does the
guest get `room_unavailable`. The client never sends a price, a room number or a guest; any it
sends are ignored.

Returns `201` with:

| Field | Type | Notes |
|---|---|---|
| `id`, `room_type_id`, `room_type_name`, `room_number` | | |
| `check_in`, `check_out`, `num_guests`, `total_price`, `status` | | As in `docs/after-booking-api.md`; `status` is `held`. |
| `hold_expires_at` | timestamp | When the hold ends if it isn't paid for. |
| `refund_deadline` | timestamp | |

The `can_cancel`, `refund_if_cancelled` and `can_modify` flags of the after-booking reservation
object aren't included: a new hold has nothing paid and can only be paid for or released.

Expired holds are also released every minute by `manage.py release_expired_holds`, run by
EventBridge Scheduler in production (RFP A.8.2).

| Error | HTTP | When |
|---|---|---|
| `not_authenticated` | 401 | Signed out, or the session ended. |
| `room_unavailable` | 409 | No room of this type is free for the whole stay any more. |
| `capacity_exceeded` | 400 | The room type can't fit the guest count. |
| `validation_error` | 400 | Bad dates or guest count, or an unknown room type. |

## Endpoints from other contracts

- `GET /api/me/reservations/{id}/` (`docs/after-booking-api.md`, #24): reloads a hold after a
  page refresh. It must also return `hold_expires_at`.
- `POST /api/reservations/{id}/cancel/` (#23): releases a hold the guest doesn't want. A held
  reservation hasn't been paid for, so there is nothing to refund.
- `POST /api/payments/intents/` (#7, #14): pays for the hold. The booking page links to checkout
  once that exists.

## Who may call what

| Endpoint | Signed out | Guest and above | Permission |
|---|---|---|---|
| `GET /api/availability/` | Yes | Yes | `AllowAny` |
| `POST /api/reservations/` | No (401) | Yes, for themselves | `IsGuest`; `guest` is always the signed-in user |
