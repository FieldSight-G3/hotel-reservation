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

## Room photos

Managers add photos of each room, so guests can see what it looks like. Anyone can read them
(a Guest or visitor only for active rooms, like the room itself); only Managers and Admins
upload or remove them. The guest pages don't show them yet.

| Endpoint | Method | What it does |
|---|---|---|
| `/api/rooms/{id}/images/` | GET | The room's photos in upload order. The first is the cover |
| `/api/rooms/{id}/images/` | POST | Upload one, as `multipart/form-data`: `image` (the file) and `alt_text` |
| `/api/rooms/{id}/images/{image_id}/` | DELETE | Remove a photo and its file. 404 if it's another room's |

```json
{ "id": 3, "room": 7, "url": "/api/media/rooms/bed.jpg", "alt_text": "Queen bed by the window" }
```

`url` is a path on the site; use it as an `<img src>`. `alt_text` is required (at most 150
characters): it is what a screen reader says instead of the photo.

| Uploading | Result |
|---|---|
| A file that isn't a picture, or not JPEG, PNG or WebP | 400 `validation_error` on `image` |
| A photo over 5 MB | 400 `validation_error` on `image` |
| No `alt_text` | 400 `validation_error` on `alt_text` |
| An 11th photo for one room | 400 `validation_error`: "A room can have at most 10 photos. Remove one first." |

Deleting a room deletes its photos and their files. Files are saved under `backend/media/`
(git-ignored) and served by Django at `/api/media/` only while `DJANGO_DEBUG` is on; a deployment
needs real file storage first.

## Room blocks

A block closes one room for some dates, for example for repairs (ROOM-2c). Like a stay, it runs
from `start_date` up to but not including `end_date`, so a guest can check in on a block's end
date. The availability search skips blocked rooms. Managers and Admins only: anyone else gets
401 or 403, even for reading.

| Endpoint | Method | What it does |
|---|---|---|
| `/api/rooms/{id}/blocks/` | GET | The room's current and upcoming blocks (not yet ended), by start date |
| `/api/rooms/{id}/blocks/` | POST | Add a block: `start_date`, `end_date`, optional `reason` (at most 200 characters) |
| `/api/rooms/{id}/blocks/{block_id}/` | DELETE | Remove a block, so the room can be booked for those dates again. 404 if it's another room's |

```json
{ "id": 5, "room": 7, "start_date": "2027-02-01", "end_date": "2027-02-04", "reason": "Repainting" }
```

`room` is read-only: it comes from the URL.

| Adding a block that | Result |
|---|---|
| Ends on or before its start | 400 `validation_error` on `end_date` |
| Starts before today (hotel time) | 400 `validation_error` on `start_date` |
| Overlaps another block of the room | 400 `validation_error`: "Room 204 is already blocked from Feb 1 to Feb 4." |
| Overlaps a held or confirmed reservation | 400 `validation_error`: "Room 204 has a held or confirmed reservation in that period." |
| Loses a race with a new booking | 409 `conflict` (the database trigger refuses it) |

Inactive rooms can have blocks too.
