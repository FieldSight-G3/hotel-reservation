from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from apps.cancellations import policy

CHECK_IN = date(2027, 1, 5)
PAID = Decimal("540.00")


@pytest.fixture(autouse=True)
def hotel_in_chicago(settings):
    settings.TIME_ZONE = "America/Chicago"


def refund(status, paid, now, check_in=CHECK_IN, deadline=None):
    """Ask the policy for the refund, using the normal deadline unless the test gives one."""
    deadline = deadline or policy.normal_refund_deadline(check_in)
    return policy.refund_for_cancellation(status, paid, check_in, deadline, now)


def test_check_in_is_at_three_in_the_afternoon_hotel_time():
    assert policy.check_in_moment(CHECK_IN) == datetime(2027, 1, 5, 21, 0, tzinfo=UTC)


def test_full_refund_at_exactly_48_hours_before_check_in():
    now = policy.check_in_moment(CHECK_IN) - timedelta(hours=48)
    assert refund("confirmed", PAID, now) == PAID


def test_no_refund_inside_48_hours():
    now = policy.check_in_moment(CHECK_IN) - timedelta(hours=47)
    assert refund("confirmed", PAID, now) == policy.NO_REFUND


@pytest.mark.parametrize(
    "check_in, deadline",
    [
        # Clocks go forward on Sunday 14 March 2027 and back on Sunday 7 November 2027.
        (date(2027, 3, 15), datetime(2027, 3, 13, 20, 0, tzinfo=UTC)),
        (date(2027, 11, 8), datetime(2027, 11, 6, 21, 0, tzinfo=UTC)),
    ],
)
def test_refund_notice_is_48_real_hours_across_a_daylight_saving_change(check_in, deadline):
    assert policy.normal_refund_deadline(check_in) == deadline
    assert refund("confirmed", PAID, deadline, check_in) == PAID
    late = deadline + timedelta(minutes=1)
    assert refund("confirmed", PAID, late, check_in) == policy.NO_REFUND


def test_refund_follows_the_stored_deadline_after_the_stay_was_moved_later():
    # Booked for 5 January, then moved to 10 February the day before check-in.
    first_deadline = policy.normal_refund_deadline(CHECK_IN)
    now = datetime(2027, 1, 20, 12, 0, tzinfo=UTC)
    assert refund("confirmed", PAID, now, date(2027, 2, 10), first_deadline) == policy.NO_REFUND


def test_unpaid_hold_can_be_cancelled_with_nothing_to_refund():
    now = policy.check_in_moment(CHECK_IN) - timedelta(days=10)
    assert refund("held", Decimal("0.00"), now) == Decimal("0.00")


def test_cannot_cancel_once_the_stay_has_started():
    with pytest.raises(policy.CancellationNotAllowed):
        refund("confirmed", PAID, policy.check_in_moment(CHECK_IN))


def test_cannot_cancel_twice():
    now = policy.check_in_moment(CHECK_IN) - timedelta(days=10)
    with pytest.raises(policy.CancellationNotAllowed):
        refund("cancelled", PAID, now)
