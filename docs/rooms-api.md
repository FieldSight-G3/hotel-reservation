# Rooms API (#11, used by #10)

Room types, rooms and amenities. Anyone can read, signed in or not, so guests can browse before
making an account. Only Hotel Managers and Administrators can change anything
(`IsManagerOrReadOnly`). Errors use the shape in `docs/api-errors.md`. Money is a decimal string
with two places.

Whether a room is free for given dates is a separate endpoint, `GET /api/availability/`
(`docs/booking-api.md`).

The Hotel Manager screens for this API live under `/manage/` in the frontend (#10). So far:
`/manage/rooms` (`ManageRoomsView.vue`), `/manage/room-types` (`ManageRoomTypesView.vue`) and
`/manage/amenities`
(`ManageAmenitiesView.vue`), reached from the "Manage" link in the top bar and its tabs.

## Endpoints

| Endpoint | Methods | Signed out / Guest | Manager, Admin |
|---|---|---|---|
| `/api/room-types/`, `/api/room-types/{id}/` | GET | Yes | Yes |
| `/api/room-types/`, `/api/room-types/{id}/` | POST, PUT, PATCH, DELETE | No (401 / 403) | Yes |
| `/api/rooms/`, `/api/rooms/{id}/` | GET | Active rooms only | All rooms |
| `/api/rooms/`, `/api/rooms/{id}/` | POST, PUT, PATCH, DELETE | No (401 / 403) | Yes |
| `/api/amenities/`, `/api/amenities/{id}/` | GET | Yes | Yes |
| `/api/amenities/`, `/api/amenities/{id}/` | POST, PUT, PATCH, DELETE | No (401 / 403) | Yes |

## Room type

```json
{
  "id": 1,
  "name": "Garden Queen",
  "description": "A quiet queen room facing the garden.",
  "max_guests": 2,
  "nightly_price": "129.00",
  "amenities": ["Wi-Fi", "Coffee maker"]
}
```

`amenities` is read and written as names. A name that isn't an amenity is a `validation_error`.

## Room

```json
{ "id": 7, "number": "204", "floor": 2, "room_type": 1, "room_type_name": "Garden Queen", "is_active": true }
```

Write `room_type` as an id. `room_type_name` is read-only.

Filters on `GET /api/rooms/`: `?room_type=<id>`, `?floor=<n>`, and for Managers
`?is_active=true|false`. A filter that isn't a whole number is a `validation_error`.

## Amenity

```json
{ "id": 3, "name": "Wi-Fi" }
```

## Rules that protect bookings

| Change | Result |
|---|---|
| Lower a room type's `max_guests` below a current or upcoming stay's guests | 400 `validation_error` on `max_guests` |
| Move a room to a room type too small for a current or upcoming stay | 400 `validation_error` on `room_type` |
| Delete a room type that still has rooms | 409 `in_use` |
| Delete a room that has reservations | 409 `in_use`. Set `is_active` to `false` instead. |
| Duplicate room number or room type name | 400 `validation_error` |
| `nightly_price` below 0, `max_guests` below 1 | 400 `validation_error` |

The first two come from the models' `clean()` checks. The database triggers enforce them anyway:
if another request changes reservations in between, the save is refused with 409 `conflict`.

Room blocks (`/api/rooms/{id}/blocks/` in the RFP) aren't in this API yet.
