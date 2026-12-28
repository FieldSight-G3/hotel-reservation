# After Booking API contract (#22 to #25)

What the My reservations, Cancel and Change Reservation pages send and expect back. The frontend
for these is built and tested against this contract with a mocked API, so the backend only has to
match it. The rules behind the amounts are in `docs/decisions.md`.

## Conventions

- Session cookie sign-in. Unsafe methods send the `X-CSRFToken` header.
- Dates are `YYYY-MM-DD`. Timestamps are ISO 8601 with a time zone.
- Money is a decimal string with two places, for example `"540.00"`. Never a float.
- A guest only ever sees their own reservations. Someone else's id returns `404`, not `403`, so ids
  can't be probed. The `/api/me/` endpoints are own-only for every role, Admins included.
- Signing in is required. An anonymous request gets `401` with the code `not_authenticated`.
- Errors use one shape, from the shared handler in `docs/api-errors.md`:

```json
{ "error": { "code": "modification_not_allowed", "message": "This reservation can no longer be changed." } }
```

## Reservation object

Returned by the list, the detail and the change endpoints.

| Field | Type | Notes |
|---|---|---|
| `id` | number | |
| `room_type_id` | number | |
| `room_type_name` | string | |
| `room_number` | string | |
| `check_in`, `check_out` | date | |
| `num_guests` | number | |
| `total_price` | money | The price of this stay. Payments are counted separately. |
| `status` | string | `held`, `confirmed`, `cancelled` or `expired`. |
| `refund_deadline` | timestamp | The last moment to cancel for a full refund. Stored on the reservation; a change can bring it forward but never later. |
| `hold_expires_at` | timestamp or null | Set while the stay is `held`; the hold page's countdown reads it. |
| `can_cancel` | boolean | From `ensure_cancellable` not raising. Hides the Cancel button. |
| `refund_if_cancelled` | money | From `refund_for_cancellation` with the stored `refund_deadline`, at request time. Counts what was really paid, less refunds, including the payment for a stay this one replaced. Shown before confirming. `"0.00"` when nothing was paid, for a hold, or when `can_cancel` is false. |
| `can_modify` | boolean | From `ensure_can_change` not raising, so it is false once a cancel has started refunding. Hides the Change button. |

## `GET /api/me/reservations/?when=upcoming|past` (#22)

The signed-in guest's reservations.

- `upcoming`: check-out is today or later and the status is `held` or `confirmed`. Soonest first.
- `past`: everything else, including cancelled and expired stays. Most recent check-in first.

Returns a list of reservation objects, not paginated. A missing or unknown `when` returns `400`
with the code `validation_error`. Ties on check-in are ordered by `id`.

## `GET /api/me/reservations/{id}/` (#22, used by #24)

One reservation object. Someone else's or a missing id returns `404` with the code `not_found`.

## `POST /api/reservations/{id}/cancel/` (#23)

No body. Applies `refund_for_cancellation`, issues the Stripe refund, then sets the status to
`cancelled`. Cancelling a reservation with a pending upgrade hold also releases that hold.

Returns the reservation object plus `refund` (money).

The guest can cancel their own reservations and an Admin can cancel anyone's. Someone else's or a
missing id returns `404` with the code `not_found`. The refund goes through `issue_refund` in
`apps/cancellations/services.py`, which never refunds more than the guest paid through Stripe, so a
stay with no payment refunds `"0.00"`. If Stripe can't be reached the stay isn't cancelled and the
answer is `502` with the code `payment_unavailable`; trying again doesn't refund twice. Until the
cancel is finished, by the guest or by `retry_refunds`, the stay can't be changed.

When an Admin cancels someone else's reservation, `refund` is everything the guest paid, even
after `refund_deadline`.

| Error | HTTP | When |
|---|---|---|
| `cancellation_not_allowed` | 409 | Check-in time has passed, or it's already cancelled or expired. |

## `GET /api/reservations/{id}/modify-options/?check_in=&check_out=&guests=` (#24)

Every room type for the requested stay, one object each:

| Field | Type | Notes |
|---|---|---|
| `room_type_id`, `room_type_name` | | |
| `max_guests` | number | The room type's capacity. |
| `available` | boolean | A room of this type is free for the whole stay. |
| `new_total` | money or null | Null when not available. |
| `difference` | money or null | From `price_difference` on what was really paid, with the reservation's `refund_deadline`: positive to pay, negative to refund, `"0.00"` when nothing changes or a cheaper change is after the deadline. |

Options are per room type, not per room. An option comes back with `available: false` and null
`new_total` and `difference` when:

- the room type can't fit the guest count. This is per option, not a `capacity_exceeded` error,
  so the guest still sees the room types that fit; or
- the only free room of this type is the guest's current room and the change shares nights with
  the current stay and costs more. That change can't be held, because the hold would overlap the
  original (see "Paying for an upgrade" in `docs/decisions.md`).

| Error | HTTP | When |
|---|---|---|
| `modification_not_allowed` | 409 | From `ensure_can_change`: not confirmed, already started, or a cancel has started refunding. |
| `validation_error` | 400 | Bad dates or guest count, from `validate_stay`, with its message. |

## `PATCH /api/reservations/{id}/` (#25)

Body:

```json
{ "room_type_id": 3, "check_in": "2027-01-05", "check_out": "2027-01-08", "guests": 2 }
```

Runs the same checks as modify-options inside a transaction, then:

- Same price or cheaper: changes the reservation in place, refunding the difference when
  `price_difference` says so. Its `refund_deadline` becomes `carried_refund_deadline` of the old
  deadline and the new check-in, so it never moves later. Returns:

```json
{ "result": "changed", "reservation": { "...": "reservation object" }, "refund": "90.00" }
```

If Stripe is down when the refund is sent, the change still stands and `refund_pending` is
`true`. The refund keeps its first amount and the `retry_refunds` command sends it later.

- More expensive: holds the new stay as a `held` reservation linked to the original, with the
  `refund_deadline` from `carried_refund_deadline`, and returns what the guest needs to pay.
  The original doesn't change until the payment succeeds. Returns `201` with the upgrade's Payment
  Intent already started:

```json
{ "result": "payment_required", "upgrade": { "id": 31, "amount_due": "60.00", "hold_expires_at": "2027-01-01T15:45:00-06:00", "client_secret": "pi_..._secret_..." } }
```

When Stripe confirms the payment, the payments webhook calls `complete_upgrade` in
`apps/modifications/services.py`, which confirms the upgrade and cancels the original in one
transaction, or cancels and refunds the upgrade if the original was cancelled first or its cancel
has started refunding.

The guest pays with the `client_secret`, or gets it again with `POST /api/payments/intents/` and
the upgrade's `id` (from #7). To
abandon it, the guest cancels the hold with `POST /api/reservations/{upgrade.id}/cancel/`. A held
reservation hasn't been paid for, so there is nothing to refund.

| Error | HTTP | When |
|---|---|---|
| `modification_not_allowed` | 409 | From `ensure_can_change`: not confirmed, already started, or a cancel has started refunding. |
| `upgrade_pending` | 409 | The reservation already has a pending upgrade. |
| `room_unavailable` | 409 | The room was taken between viewing options and confirming. |
| `capacity_exceeded` | 400 | The chosen room type can't fit the guest count. |
| `validation_error` | 400 | Bad dates or guest count, from `validate_stay`, with its message. |

## Scheduled commands

Run these from `backend/` on a schedule (every few minutes is fine):

- `uv run python manage.py retry_refunds` resends refunds left pending by a Stripe outage, for the
  amount first planned under their key, so a retry never refunds twice. It then
  cancels every stay that is still confirmed although its cancel's refund has been sent, even
  after check-in time, and releases its pending upgrade.
- `uv run python manage.py expire_upgrades` expires upgrade holds whose time ran out and cancels
  their open payments. Change options, the change endpoint, availability searches, new holds and
  `release_expired_holds` also do this first. A payment that lands after the hold expired is
  refunded by `complete_upgrade`.

## What we need from other issues

- **#6 Reservation model:** the fields above, including the stored `refund_deadline`, a link from
  an upgrade hold to the reservation it replaces, the no-overlap constraint, and a way to ask
  whether a room type has a free room for a stay and what it costs.
- **#7 Payments:** a refund call that takes a payment, an amount and an idempotency key, and a
  Payment Intent for an upgrade's amount due.
- **#3 Sign-in and roles:** `IsOwnerOrAdmin` for the `/api/reservations/{id}/...` endpoints.
