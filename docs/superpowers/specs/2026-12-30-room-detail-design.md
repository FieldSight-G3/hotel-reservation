# Room detail page (#11): design

Status: approved 2026-12-30.

## Why

Issue #11 asks for a room detail page with live availability. Guests should be able to read about
a room, see whether it's free for their stay, and start booking it.

## Goals

- One page per room type, because guests book a type and the server picks the room number.
- Opens without sign-in or dates, so links can be shared. The stay is kept in the URL.
- Shows name, description, capacity, amenities and nightly price.
- A stay form (check-in, check-out, guests) answers "Available" with the total, or says why not:
  fully booked, or too small for the guests. It rechecks every 30 seconds.
- "Book this room" opens the existing review step. Sign-in and the 15-minute hold are unchanged.
- When unavailable, link to the other rooms for the same stay.
- Every room card on the booking page links here, including unavailable ones. The stay and the
  filters carry over both ways.
- Unknown room type: a "not found" message. Failed load: "Try again".

## Non-goals

- A calendar of free nights, photos, or pages for individual room numbers.
- Changes to the server, the hold or payment.

## Approaches

1. **Check a chosen stay (picked).** Reuses the room type and availability endpoints, so it always
   agrees with the booking page. Guests with flexible dates must try dates one at a time.
2. **Month calendar.** Better for flexible dates, but needs a new endpoint. It can mislead: every
   night may have a free room while no single room is free for the whole stay.

## How

- Route `/rooms/:id`, using the same query keys as the booking page.
- Data: `GET /api/room-types/{id}/` and `GET /api/availability/`, through the existing
  `useAvailability`.
- Reuse `StaySearchForm`, `readDraft`/`draftQuery` and `readFilters`/`filterQuery`.
- Component tests cover each goal above.

## Left to the builder

Exact wording and layout, within the existing Vuetify theme.
