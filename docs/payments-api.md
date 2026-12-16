# Payments contract (#7)

How the booking, cancel and change flows take and return money. Call the functions below; don't
create `Payment` or `Refund` rows or call Stripe yourself. Errors and money use the same formats
as the After Booking API contract (`docs/after-booking-api.md`).

## Python functions

In `apps.payments.services`:

| Function | Use it when | Returns |
|---|---|---|
| `amount_due(reservation)` | Showing what a held booking or upgrade will cost | Dollars. For an upgrade, only the difference. |
| `amount_paid(reservation)` | You need what the guest has paid, less refunds | Dollars. Includes the payment for the reservation it replaced. |
| `refund_reservation(reservation, amount, key)` | A cancellation or cheaper change returns money | The refunds made |
| `cancel_open_payment(reservation)` | Before expiring or abandoning a hold | `True` if the hold can be released |

### Rules for callers

1. **Call `refund_reservation` and `cancel_open_payment` outside `transaction.atomic()`.** They
   save and commit before contacting Stripe, and raise `RuntimeError` inside a transaction.
2. **Refund first, then change the reservation.** If the refund raises, leave the reservation as it
   is and show the error. Trying again with the same key finishes the same refund.
3. **Use a key that stays the same on retry** and differs between refunds, such as `cancel-42`.
   Two separate changes to one reservation need two different keys.
4. **After an upgrade, refund the new reservation**, not the one it replaced. The refund is split
   over both payments for you.
5. **If `cancel_open_payment` returns `False`, don't release the hold.** The guest has just paid and
   the webhook is on its way.

```python
paid = amount_paid(reservation)
amount = refund_for_cancellation(status, paid, check_in, reservation.refund_deadline, now)
refund_reservation(reservation, amount, key=f"cancel-{reservation.pk}")
# then set the status to cancelled
```

Every error is a `PaymentError` with a `code`, a `status_code` and a message that is safe to show.

## `POST /api/payments/intents/`

Starts or continues paying for a held reservation or upgrade. Guests can pay for their own and
Admins for any.

```json
{ "reservation_id": 31 }
```

```json
{
  "payment_id": 12,
  "amount": "60.00",
  "status": "requires_payment",
  "hold_expires_at": "2027-01-01T21:45:00Z",
  "client_secret": "pi_..._secret_..."
}
```

Calling it again returns the same payment, so a double-click or a retry after a declined card can't
charge twice. Pass `client_secret` to Stripe's payment form. Never log or store it.

| Error | HTTP | When |
|---|---|---|
| `validation_error` | 400 | `reservation_id` is missing or isn't a number. |
| `not_found` | 404 | No such reservation, or it's someone else's. |
| `hold_expired` | 409 | The reservation isn't held any more. |
| `already_paid` | 409 | It has been paid for. |
| `nothing_to_pay` | 409 | Earlier payments cover the price. |
| `payment_unavailable` | 502 | Stripe couldn't be reached. Safe to retry. |

## In tests

Every test uses an in-memory fake instead of Stripe. Ask for the `payment_gateway` fixture to check
what was charged (`.charged`) or refunded (`.refunds`), or set `.is_down = True` to test an outage.

## Still to come (#17)

Stripe's webhook will mark payments as paid or failed. When one succeeds it needs a function that
confirms the reservation: for a new booking from #12, and for an upgrade from #25.

## Design choices

- **One live payment per reservation**, enforced by the database
  (`payment_one_live_per_reservation`). A declined payment is retried, not replaced.
- **Refunds have their own table.** One payment can have several partial refunds, each with its own
  Stripe ID and status.
- **Refunds are saved before Stripe is called.** A pending refund counts as money already returned,
  so a crash can't lead to refunding twice.
