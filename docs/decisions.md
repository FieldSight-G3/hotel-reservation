# Design decisions

Short records of choices the team made and why. Add new decisions at the end.

## Cancellation policy (#23)

**Decision:** a guest gets a full refund when they cancel at least 48 hours before check-in
(15:00 hotel time on the check-in date), and no refund after that. The hotel's time zone is
America/Chicago (`TIME_ZONE`), and the 48 hours are real hours, so a daylight saving change
doesn't make the window 47 or 49 hours. Each reservation stores this refund deadline when it's
booked, and the policy goes by the stored deadline (see "Changing a reservation" for why). A
reservation can't be cancelled once check-in time has passed, or when it's already cancelled or
expired. An unpaid hold can be cancelled, with nothing to refund.
When an Admin cancels a guest's reservation, the guest gets back everything they paid, even
after the deadline, because the hotel caused it. An Admin cancelling their own stay gets the
normal rule.

**Why:** one clear rule is easy for guests to understand and easy to show before they confirm.
A 48-hour window is common in hotels and gives the hotel time to resell the room.

**Where:** `backend/apps/cancellations/policy.py`. The cancel service and the API serializers
both call it, so the refund the guest sees is the refund they get.

**Alternatives considered:** a partial refund (for example 50%) inside 48 hours, or different
windows per room type. Both add rules guests have to read, with little benefit for this project.

## Changing a reservation (#24, #25)

**Decision:** only confirmed reservations can be changed, and only before check-in time. When the
new stay costs more, the guest pays the full difference. When it costs less, the difference is
refunded up to the reservation's refund deadline (the cancellation window), and nothing is
refunded after it.

A change keeps the reservation's first refund window: the deadline becomes the earlier of the
stored one and the new stay's normal one (48 hours before its check-in). Moving a stay earlier
brings the deadline forward; moving it later keeps the old deadline. A change made in place keeps
the reservation's deadline that way, and an upgrade hold starts with its original's.

**Why:** using the cancellation window stops a guest from avoiding the no-refund rule by
downgrading to a cheaper stay at the last minute. One rule for both flows is easier to explain.
Keeping the first window closes another way round it: changes are allowed up to check-in and a
same-price change costs nothing, so without it a guest could move their dates a month out the day
before check-in, then cancel later for a full refund.

**Where:** `backend/apps/modifications/policy.py` (`price_difference` and
`carried_refund_deadline`), which reuses the cancellation policy's check-in time and notice
window. The reservation model stores the deadline and applies the same rule when it's saved.
The change page shows every room type for the new dates with its availability, new total and
difference, so the guest can compare before choosing.

## Paying for an upgrade (#25)

**Decision:** when a change costs more, the new stay is held first, as a `held` reservation linked
to the original, under the same 15-minute hold and no-overlap rules as a new booking. The guest
then pays the difference. When the payment succeeds, one transaction confirms the new reservation
and cancels the original, as long as the original is still confirmed. Otherwise the payment is
refunded. Other rules:

- A reservation can have only one pending upgrade at a time.
- A failed payment keeps the hold so the guest can retry. The hold is released when it expires or
  the guest chooses "Keep my current room" (or cancels the held stay from My reservations), and
  the original is never touched. Leaving the page doesn't release it: a closed tab can't be
  relied on to tell the server, and a payment step that leaves the page (such as a card check)
  would release a hold that is being paid for.
- Cancelling the original also releases its pending upgrade and cancels that payment.
- A change that keeps the same room and shares nights with the original is only offered when it
  costs the same or less, and is made in place, because the hold can't overlap the original.

**Why:** holding first means the guest never pays for a room someone else takes in the meantime,
and the original stay is safe until the new one is paid for.

**Alternatives considered:** changing the reservation first and charging afterwards, which leaves a
changed stay unpaid if the payment fails; and letting an upgrade hold overlap its own original,
which needed extra rules to stop two pending upgrades double-booking a room.
