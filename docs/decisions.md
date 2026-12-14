# Design decisions

Short records of choices the team made and why. Add new decisions at the end.

## Cancellation policy (#23)

**Decision:** a guest gets a full refund when they cancel at least 48 hours before check-in
(15:00 hotel time on the check-in date), and no refund after that. A reservation can't be
cancelled once check-in time has passed, or when it's already cancelled or expired. An unpaid
hold can be cancelled, with nothing to refund.

**Why:** one clear rule is easy for guests to understand and easy to show before they confirm.
A 48-hour window is common in hotels and gives the hotel time to resell the room.

**Where:** `backend/apps/cancellations/policy.py`. The cancel service and the API serializers
both call it, so the refund the guest sees is the refund they get.

**Alternatives considered:** a partial refund (for example 50%) inside 48 hours, or different
windows per room type. Both add rules guests have to read, with little benefit for this project.

## Changing a reservation (#24, #25)

**Decision:** only confirmed reservations can be changed, and only before check-in time. When the
new stay costs more, the guest pays the full difference. When it costs less, the difference is
refunded with at least 48 hours' notice (the cancellation window), and nothing is refunded inside
that window.

**Why:** using the cancellation window stops a guest from avoiding the no-refund rule by
downgrading to a cheaper stay at the last minute. One rule for both flows is easier to explain.

**Where:** `backend/apps/modifications/policy.py`, which reuses the cancellation policy's
check-in time and notice window. The change page shows every room type for the new dates with
its availability, new total and difference, so the guest can compare before choosing.
