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
  "failure_message": "",
  "hold_expires_at": "2027-01-01T21:45:00Z",
  "client_secret": "pi_..._secret_..."
}
```

Calling it again returns the same payment, so a double-click or a retry after a declined card can't
charge twice. Pass `client_secret` to Stripe's payment form. Never log or store it.

After a declined card, `status` is `failed` and `failure_message` says why, in words meant for the
guest, such as "Your card was declined." Show it with a Retry button while the hold lasts.

| Error | HTTP | When |
|---|---|---|
| `validation_error` | 400 | `reservation_id` is missing or isn't a number. `fields` says which. |
| `not_found` | 404 | No such reservation, or it's someone else's. |
| `hold_expired` | 409 | The reservation isn't held any more. |
| `already_paid` | 409 | It has been paid for. |
| `nothing_to_pay` | 409 | Earlier payments cover the price. |
| `payment_unavailable` | 502 | Stripe couldn't be reached. Safe to retry. |

## In tests

Every test uses an in-memory fake instead of Stripe. Ask for the `payment_gateway` fixture to check
what was charged (`.charged`) or refunded (`.refunds`), or set `.is_down = True` to test an outage.

## `POST /api/webhooks/stripe/` (#17)

Stripe calls this; the app never does. It needs no sign-in or CSRF token, so it checks every call's
`Stripe-Signature` against `STRIPE_WEBHOOK_SECRET` and refuses anything else with
`invalid_signature` (400). Signatures older than 5 minutes are refused too, so an event can't be
replayed. Without the secret it answers `webhook_not_configured` (503).

| Stripe event | What happens |
|---|---|
| `payment_intent.succeeded` | The payment is marked `succeeded`, then the reservation confirmed: a new booking here, an upgrade by Logan's `complete_upgrade`. A booking whose hold was released before the payment arrived is refunded in full instead. |
| `payment_intent.payment_failed` | The payment is marked `failed` with the reason. The hold stays, so the guest can retry the same payment. A failure never undoes a success. |
| Anything else | Acknowledged and ignored. |

Each event is recorded in `StripeEvent` once it has been handled, and a repeat is ignored. If
handling fails, for example because Stripe is down during a refund, the event isn't recorded and
the answer is an error, so Stripe sends it again later and the retry finishes the job.

**Releasing a hold:** call `cancel_open_payment` first (see the rules above). If a hold is released
without it, a guest still on the payment page can pay; the webhook then refunds them, but they see
a charge and a refund instead of a clear "your hold ended" message.

### Trying it locally

1. Install the [Stripe CLI](https://docs.stripe.com/stripe-cli) and run `stripe login`.
2. Run `stripe listen --events payment_intent.succeeded,payment_intent.payment_failed --forward-to localhost:8000/api/webhooks/stripe/`
   (newer CLI versions require `--events`). It prints a `whsec_...`
   secret: put it in `backend/.env` as `STRIPE_WEBHOOK_SECRET` and restart Django.
3. Pay with test card `4242 4242 4242 4242` to succeed, or `4000 0000 0000 0002` to be declined.

## Checkout page (#14)

`frontend/src/components/payments/PaymentForm.vue` takes payment for any held reservation, with
Stripe's Payment Element (cards and wallets). Card details go straight from the browser to Stripe.

```vue
<PaymentForm :reservation-id="hold.id" @paid="onPaid" />
```

- It starts the payment itself, so the page passes only the reservation's ID, never an amount.
- It handles declines, retries and errors: a declined card shows Stripe's reason, and Pay works
  again on the same payment. The button is disabled while a payment is confirming.
- `paid` means Stripe accepted the money. The reservation is confirmed a moment later by the
  webhook, so reload it until its status is `confirmed`. The hold page does this every 2 seconds
  (`useHold(id, waitingForConfirmation)` in `composables/useBooking.js`).
- It's on the hold page for new bookings and in `ConfirmChange.vue` for upgrades.
- It needs `VITE_STRIPE_PUBLISHABLE_KEY` in `frontend/.env.local`, from the same Stripe account as
  `STRIPE_SECRET_KEY`. Without it, the form says online payment isn't available.
- In component tests, stub it (`stubs: { PaymentForm: … }`); its own tests mock Stripe.js.

## Design choices

- **One live payment per reservation**, enforced by the database
  (`payment_one_live_per_reservation`). A declined payment is retried, not replaced.
- **Refunds have their own table.** One payment can have several partial refunds, each with its own
  Stripe ID and status.
- **Refunds are saved before Stripe is called.** A pending refund counts as money already returned,
  so a crash can't lead to refunding twice. A retry must therefore pass the amount first planned
  under its key, not a fresh `amount_paid`, which no longer counts the pending refund.
- **The payment is recorded before the reservation is confirmed**, in two steps rather than one
  transaction, because confirming may need to refund through Stripe. Both steps are safe to repeat,
  and the event is only recorded once both are done.
