from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest

from apps.cancellations import policy as cancellations
from apps.modifications import policy

CHECK_IN = date(2027, 1, 5)
PAID = Decimal("540.00")
# 48 hours before 15:00 on 5 January in Chicago.
DEADLINE = datetime(2027, 1, 3, 21, 0, tzinfo=UTC)
WEEK_BEFORE = DEADLINE - timedelta(days=5)


@pytest.fixture(autouse=True)
def hotel_in_chicago(settings):
    settings.TIME_ZONE = "America/Chicago"


def test_dearer_stay_charges_the_difference():
    difference = policy.price_difference(PAID, Decimal("600.00"), DEADLINE, WEEK_BEFORE)
    assert difference == Decimal("60.00")


def test_cheaper_stay_refunds_the_difference_until_the_refund_deadline():
    assert policy.price_difference(PAID, Decimal("450.00"), DEADLINE, DEADLINE) == Decimal("-90.00")


def test_cheaper_stay_refunds_nothing_after_the_refund_deadline():
    late = DEADLINE + timedelta(hours=1)
    assert policy.price_difference(PAID, Decimal("450.00"), DEADLINE, late) == Decimal("0.00")


def test_moving_a_stay_later_keeps_its_refund_deadline():
    assert policy.carried_refund_deadline(DEADLINE, date(2027, 2, 10)) == DEADLINE


def test_moving_a_stay_earlier_brings_its_refund_deadline_forward():
    later_deadline = cancellations.normal_refund_deadline(date(2027, 2, 10))
    assert policy.carried_refund_deadline(later_deadline, CHECK_IN) == DEADLINE


def test_moving_the_dates_out_a_day_before_check_in_does_not_win_back_a_full_refund():
    new_check_in = date(2027, 2, 5)
    deadline = policy.carried_refund_deadline(DEADLINE, new_check_in)
    later = cancellations.check_in_moment(CHECK_IN) + timedelta(days=6)
    refund = cancellations.refund_for_cancellation("confirmed", PAID, new_check_in, deadline, later)
    assert refund == cancellations.NO_REFUND


def test_cannot_change_a_stay_that_has_started_or_is_not_confirmed():
    with pytest.raises(policy.ModificationNotAllowed):
        policy.ensure_modifiable("confirmed", CHECK_IN, cancellations.check_in_moment(CHECK_IN))
    with pytest.raises(policy.ModificationNotAllowed):
        policy.ensure_modifiable("cancelled", CHECK_IN, WEEK_BEFORE)


def test_new_stay_must_have_valid_dates_and_fit_the_room():
    today = date(2027, 1, 1)
    policy.validate_stay(date(2027, 1, 5), date(2027, 1, 8), 2, 2, today)
    with pytest.raises(policy.InvalidStay, match="after check-in"):
        policy.validate_stay(date(2027, 1, 8), date(2027, 1, 8), 2, 2, today)
    with pytest.raises(policy.InvalidStay, match="at most 2 guests"):
        policy.validate_stay(date(2027, 1, 5), date(2027, 1, 8), 3, 2, today)
