# Data model sketch

A first draft for the team to change. Django's built-in `User` and `Group`
cover accounts and roles. Names below are suggestions.

```mermaid
erDiagram
    USER ||--o| PROFILE : has
    USER ||--o{ PAYMENT_METHOD : saves
    USER ||--o{ RESERVATION : books
    ROOM_TYPE ||--o{ ROOM : groups
    ROOM_TYPE }o--o{ AMENITY : offers
    ROOM ||--o{ RESERVATION : "is booked in"
    ROOM ||--o{ ROOM_BLOCK : "closed by"
    RESERVATION |o--o{ RESERVATION : "replaced by upgrade"
    RESERVATION ||--o{ PAYMENT : "paid by"
    PAYMENT ||--o{ REFUND : "refunded by"

    PROFILE {
        bigint user_id FK
        string phone
        string stripe_customer_id
        json preferences
    }
    PAYMENT_METHOD {
        bigint user_id FK
        string stripe_payment_method_id
        string brand
        string last4
        bool is_default
    }
    ROOM_TYPE {
        string name UK
        text description
        int max_guests "CHECK > 0"
        decimal nightly_price "CHECK >= 0, one rate per room type"
    }
    AMENITY {
        string name UK
    }
    ROOM {
        string number UK
        bigint room_type_id FK
        int floor
        bool is_active
    }
    ROOM_BLOCK {
        bigint room_id FK
        date start_date
        date end_date "CHECK > start_date"
        string reason
    }
    RESERVATION {
        bigint guest_id FK
        bigint room_id FK
        date check_in
        date check_out "CHECK > check_in"
        int num_guests "CHECK > 0"
        string status "held, confirmed, cancelled, expired"
        datetime hold_expires_at "set when held"
        decimal total_price "CHECK >= 0"
        datetime refund_deadline "full refund until then; never moved later"
        bigint replaces_id FK "a held upgrade's original"
    }
    PAYMENT {
        bigint reservation_id FK
        string stripe_payment_intent_id UK
        string idempotency_key UK
        decimal amount "CHECK > 0"
        string status "requires_payment, failed, succeeded, cancelled"
        string failure_message
        string receipt_url
        datetime paid_at "set when succeeded"
    }
    REFUND {
        bigint payment_id FK
        string stripe_refund_id UK
        string idempotency_key "unique per payment"
        decimal amount "CHECK > 0"
        string status "pending, succeeded, failed"
    }
    STRIPE_EVENT {
        string event_id UK "ignores repeat webhooks"
        string event_type
    }
```

## The rules that protect integrity

- **No double booking.** A PostgreSQL `ExclusionConstraint` on `Reservation`
  (`reservation_no_overlapping_active_stays`): `room WITH =` and
  `daterange(check_in, check_out, '[)') WITH &&`, with the condition
  `status IN ('held', 'confirmed')`. Needs `btree_gist` (`BtreeGistExtension()` in a
  migration). A cancelled or expired reservation stops blocking the room. The `[)` bounds
  allow check-out day = next check-in day.
- **Capacity.** `num_guests <= room_type.max_guests` crosses tables, so a
  `CheckConstraint` can't express it. Constraint triggers (`reservation_guests_within_capacity`)
  reject a held or confirmed reservation over capacity, and a change to a room type's
  `max_guests` or a room's type that would leave a current or future one over capacity.
  "Current" is by the hotel's date (`hotel_date()`, America/Chicago), the same date Django uses.
- **No booking a blocked room.** Constraint triggers on `ROOM_BLOCK` and `RESERVATION`
  (`roomblock_reservation_no_overlap`) reject a block over a held or confirmed reservation,
  and a held or confirmed reservation inside a block. Each locks the room's row first.
- **Holds.** A booking starts as `held` with `hold_expires_at` (for example, 15 minutes).
  The webhook moves it to `confirmed` when the PaymentIntent succeeds. A scheduled
  command marks unpaid holds `expired`, which frees the dates.
- **Refund deadline.** Each reservation stores the last moment it can be cancelled for a full
  refund: 48 hours before 15:00 hotel time on check-in. `Reservation.save` sets it, gives an
  upgrade hold its original's, and on any change keeps the earlier of the current deadline and
  the new stay's, so moving a stay later can't extend the refund window.
- **No double charge.** A reservation has at most one payment that isn't cancelled
  (`payment_one_live_per_reservation`), and its PaymentIntent is created with a Stripe
  idempotency key stored on `Payment` (unique). See [payments](payments-api.md).
- **No card data.** Only Stripe IDs, brand and last 4 digits are stored.
