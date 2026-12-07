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
    ROOM_TYPE ||--o{ RATE : "priced by"
    ROOM ||--o{ RESERVATION : "is booked in"
    ROOM ||--o{ AVAILABILITY_BLOCK : "closed by"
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
        string name
        text description
        int max_guests "CHECK > 0"
        decimal base_nightly_price "CHECK >= 0"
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
    RATE {
        bigint room_type_id FK
        date start_date
        date end_date
        decimal nightly_price "CHECK >= 0"
    }
    AVAILABILITY_BLOCK {
        bigint room_id FK
        daterange period
        string reason
    }
    RESERVATION {
        bigint guest_id FK
        bigint room_id FK
        daterange stay "check_out > check_in"
        int num_guests "CHECK > 0"
        string status "held, confirmed, cancelled, expired"
        datetime hold_expires_at
        decimal total_price "CHECK >= 0"
    }
    PAYMENT {
        bigint reservation_id FK
        string stripe_payment_intent_id UK
        string idempotency_key UK
        decimal amount "CHECK >= 0"
        string status "requires_payment, succeeded, failed"
        string receipt_url
    }
    REFUND {
        bigint payment_id FK
        string stripe_refund_id UK
        decimal amount "CHECK > 0"
        string status
    }
```

## The rules that protect integrity

- **No double booking.** A PostgreSQL `ExclusionConstraint` on `Reservation`:
  `room WITH =` and `stay WITH &&`, with the condition `status IN ('held', 'confirmed')`.
  Needs `btree_gist` (`BtreeGistExtension()` in a migration). A cancelled or
  expired reservation stops blocking the room. Store the stay as a
  `DateRangeField` with `[)` bounds so that check-out day = next check-in day is allowed.
- **Capacity.** `num_guests <= room_type.max_guests` crosses tables, so a
  `CheckConstraint` can't express it. Enforce it in the booking service, and add a
  trigger in a migration if the team wants a database guarantee as well.
- **Holds.** A booking starts as `held` with `hold_expires_at` (for example, 15 minutes).
  The webhook moves it to `confirmed` when the PaymentIntent succeeds. A scheduled
  command marks unpaid holds `expired`, which frees the dates.
- **No double charge.** One PaymentIntent per reservation attempt, created with a
  Stripe idempotency key stored on `Payment` (unique).
- **No card data.** Only Stripe IDs, brand and last 4 digits are stored.
