# Room Detail Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give each room type a page where guests read about it, check their dates and start booking.

**Architecture:** A new `RoomDetailView` at `/rooms/:id` loads the room type, and reuses `useAvailability` for the stay in the URL. "Book this room" hands over to the booking page's review step. No server changes.

**Tech Stack:** Vue 3, Vue Router, TanStack Query, Vuetify, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-30-room-detail-design.md`

## Global Constraints

- No server, hold or payment changes. No calendar, photos or room-number pages.
- The page opens signed out and without dates. The stay and filters stay in the URL query.
- Availability rechecks every 30 seconds (`useAvailability` already does this).
- Commit messages have no co-author trailer.
- Run tests from an uppercase drive path; from `d:\` every Vitest file fails at startup. In PowerShell:
  `Set-Location D:\Users\Skillstorm\Github\hotel-reservation\frontend; npx vitest run`

## Review Focus

- A link with past or malformed dates: show the form's errors and don't ask the server (Task 2).
- The availability check fails: show "Try again", never a stale "Available" (Task 2).
- The room type is missing from the availability answer: say it's no longer offered (Task 2).
- Going from one room's page to another: show the new room, not the old one (Task 1).
- The price changed since the page loaded: show the availability answer's nightly price (Task 2).

---

### Task 1: The page and its room information

**Files:**
- Create: `frontend/src/views/RoomDetailView.vue`
- Modify: `frontend/src/api/catalog.js`, `frontend/src/composables/useBooking.js`, `frontend/src/router/bookingRoutes.js`
- Test: `frontend/src/__tests__/RoomDetailView.spec.js`

**Interfaces:**
- Consumes: `apiFetch`, `readDraft`, `draftQuery`, `readFilters`, `filterQuery`, `toFormErrors`.
- Produces: `fetchRoomType(id)`; `useRoomType(id)` with query key `['room-types', String(id)]`; route name `room-detail`, path `/rooms/:id(\\d+)`, title `Room details`.

- [ ] **Step 1: Install declared packages.** Run `npm ci` in `frontend`, then the full tests. Expected: 16 files pass. If not, stop and report before changing code.

- [ ] **Step 2: Write the failing tests.** Copy the mount pattern of `BookingView.spec.js`, with routes `room-detail`, `booking` (stub) and `login` (stub). Fixture: `{ id: 1, name: 'Garden Queen', description: 'A quiet room by the garden.', max_guests: 2, nightly_price: '120.00', amenities: ['Wi-Fi'] }`, served from `GET /api/room-types/1/`.

| Test | Assertions |
|---|---|
| shows the room without dates or sign-in | `h1` is `Garden Queen`; text has the description, `Sleeps up to 2`, `Wi-Fi`, `$120.00 a night`; exactly 1 request |
| says when the room does not exist (404) | `[data-test="room-not-found"]` exists; no `[data-test="retry-room"]` |
| offers another try when loading fails (500, then 200) | click `[data-test="retry-room"]`; `h1` is `Garden Queen` |
| shows the new room when the id changes | push `/rooms/2` (`Willow Suite`); `h1` is `Willow Suite` |
| goes back to the rooms with the stay and filters | from `?check_in&check_out&guests=2&amenity=Wi-Fi`, `[data-test="back-to-rooms"]` `href` resolves to `booking` with that query plus `step: 'room'` |

- [ ] **Step 3: Run `npx vitest run src/__tests__/RoomDetailView.spec.js`.** Expected: FAIL, `RoomDetailView.vue` not found.

- [ ] **Step 4: Implement.** `useRoomType(id: MaybeRefOrGetter<string>)` sets `retry: false`, so a missing room shows at once and "Try again" covers the rest. Show a skeleton while loading. The back link always asks for `step: 'room'`; `currentStep` already falls back to the stay step when dates are missing.

- [ ] **Step 5: Run the same tests.** Expected: PASS.

- [ ] **Step 6: Commit** the five files: `Add a room detail page (#11)`.

### Task 2: Check a stay and book

**Files:**
- Modify: `frontend/src/views/RoomDetailView.vue`, `frontend/src/booking/stay.js`, `frontend/src/components/RoomTypeOption.vue`
- Test: `frontend/src/__tests__/RoomDetailView.spec.js`, `frontend/src/__tests__/stay.spec.js`

**Interfaces:**
- Consumes: `useAvailability(stay, enabled)`, `isStayValid(draft, today)`, `StaySearchForm`.
- Produces: `unavailableReason(option, guests): string` in `booking/stay.js`, moved from `RoomTypeOption`, which now calls it. Its wording is unchanged: `Sleeps at most 1 guest` / `Fully booked for these dates`.

- [ ] **Step 1: Write the failing tests.** `stay.spec.js`: both `unavailableReason` messages. `RoomDetailView.spec.js`, using the stay and option shape from `BookingView.spec.js`:

| Test | Assertions |
|---|---|
| checks the stay from the form | submit dates and 2 guests; URL query is the stay; `[data-test="stay-available"]` contains `$360.00` and `3 nights` |
| books the room, going to review | click `[data-test="book-room"]`; route is `booking` with the stay, filters, `room_type: '1'`, `step: 'review'` |
| says when it's fully booked | `[data-test="stay-unavailable"]` contains `Fully booked for these dates`; no `book-room`; `[data-test="other-rooms"]` links to `booking`, `step: 'room'`, same stay |
| says when it's too small | with 3 guests, contains `Sleeps at most 2 guests` |
| keeps a past check-in out | text has `Check-in must be today or later.`; no availability request |
| offers another try when the check fails (500, then 200) | no `stay-available` at first; click `[data-test="retry-stay"]`; then `stay-available` exists |
| says when the room is no longer offered (answer `[]`) | `stay-unavailable` contains `This room is no longer offered`; no `book-room` |
| shows the latest nightly price | option says `130.00`; text has `$130.00 a night`, not `$120.00 a night` |

- [ ] **Step 2: Run both spec files.** Expected: the new tests FAIL.

- [ ] **Step 3: Implement.** Submitting uses `router.replace`, so the back button returns to where the guest came from. Pass `submit-label="Check"`, and `show-errors` when the URL has either date. Announce the result with `role="status"`. On error, show only `FormAlerts` and the retry button.

- [ ] **Step 4: Run both spec files and `BookingView.spec.js`.** Expected: PASS.

- [ ] **Step 5: Commit** the five files: `Check dates and book from the room detail page (#11)`.

### Task 3: Link to it from the booking page

**Files:**
- Modify: `frontend/src/components/RoomTypeOption.vue`, `frontend/src/views/BookingView.vue`, `docs/booking-api.md`
- Test: `frontend/src/__tests__/BookingView.spec.js`

**Interfaces:**
- Consumes: route `room-detail`.
- Produces: required `RoomTypeOption` prop `detailsTo: Object`, a route location.

- [ ] **Step 1: Write the failing test** `links every room to its details, keeping the stay and filters`. Add a stub `room-detail` route to the test router. With `amenity=Wi-Fi`, the link `[data-test="room-details"]` resolves to `room-detail`, id `1`, with the stay and `amenity`. Without filters, all 3 cards have the link, including unavailable ones, and its `aria-label` is `View details of Garden Queen` on the first.

- [ ] **Step 2: Run `BookingView.spec.js`.** Expected: the new test FAILS.

- [ ] **Step 3: Implement.** Add a "View details" link to the card. `BookingView` builds its location from `draftQuery(draft)` with no step, plus `filterQuery(filters)`.

- [ ] **Step 4: Update `docs/booking-api.md`.** Say that `/rooms/:id` uses `GET /api/room-types/{id}/` and the availability endpoint, and that filters run in the page, replacing the paragraph that says they'll be added to the endpoint later.

- [ ] **Step 5: Verify everything.** Run `npx vitest run`, `npm run check:lint`, `npm run check:format` and `npm run build`. Expected: all pass. Then open the page in the running app and check an available room, a full room and an unknown id.

- [ ] **Step 6: Commit** the four files: `Link rooms to their detail page (#11)`.
