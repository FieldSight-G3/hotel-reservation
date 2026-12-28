import threading
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.db import IntegrityError, OperationalError, connection, transaction
from django.utils import timezone
from psycopg.errors import DeadlockDetected

from apps.modifications import services
from apps.payments.tests.conftest import pay
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation
from apps.reservations.tests.conftest import (
    make_guest,
    make_reservation,
    make_room,
    make_room_type,
)

THREADS = 10


def run_at_once(book):
    """Run ``book(i)`` in 10 threads released together; return the outcome of each."""
    barrier = threading.Barrier(THREADS)
    outcomes = []

    def worker(i):
        try:
            barrier.wait()
            with transaction.atomic():
                book(i)
            outcomes.append("booked")
        except IntegrityError:
            outcomes.append("rejected")
        except OperationalError as error:
            # Inserts for the same nights that check the exclusion constraint at the same time
            # wait for each other, so Postgres may reject them as a deadlock instead of an
            # exclusion violation. Either way the booking is rolled back.
            if not isinstance(error.__cause__, DeadlockDetected):
                raise
            outcomes.append("rejected")
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(THREADS)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return outcomes


@pytest.mark.django_db(transaction=True)
def test_concurrent_booking_only_one_succeeds():
    room = make_room()
    guest = make_guest()

    def book(i):
        make_reservation(room, date(2027, 1, 5), date(2027, 1, 8), guest=guest)

    outcomes = run_at_once(book)
    assert outcomes.count("booked") == 1
    assert outcomes.count("rejected") == 9
    assert Reservation.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_concurrent_bookings_of_different_nights_all_succeed():
    room = make_room()
    guest = make_guest()
    first_night = date(2027, 1, 5)

    def book(i):
        check_in = first_night + timedelta(days=i)
        make_reservation(room, check_in, check_in + timedelta(days=1), guest=guest)

    outcomes = run_at_once(book)
    assert outcomes == ["booked"] * THREADS
    assert Reservation.objects.count() == THREADS


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("nightly_price", ["100.00", "200.00"], ids=["in_place", "upgrade"])
def test_concurrent_changes_onto_the_last_free_room_only_one_succeeds(nightly_price):
    standard = make_room_type(nightly_price=Decimal("100.00"))
    target = make_room_type(nightly_price=Decimal(nightly_price))
    make_room(target)
    check_in = hotel_today() + timedelta(days=10)
    stays = [
        make_reservation(
            make_room(standard),
            check_in,
            check_in + timedelta(days=3),
            total_price=Decimal("300.00"),
        )
        for _ in range(2)
    ]
    for stay in stays:
        pay(stay)
    barrier = threading.Barrier(len(stays))
    outcomes = []

    def worker(stay):
        try:
            barrier.wait()
            services.change_reservation(
                stay, target, check_in, check_in + timedelta(days=3), 1, timezone.now()
            )
            outcomes.append("changed")
        except services.RoomUnavailable:
            outcomes.append("rejected")
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(stay,)) for stay in stays]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["changed", "rejected"]
    taken = Reservation.objects.filter(room__room_type=target, status__in=["held", "confirmed"])
    assert taken.count() == 1
