from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.cancellations import policy

CHECK_IN = date(2027, 1, 5)
PAID = Decimal("540.00")

def test_full_refund_at_exactly_48_hours_before_check_in():
    now = policy.check_in_moment(CHECK_IN) - timedelta(hours=48)
    assert policy.refund_for_cancellation("confirmed", PAID, CHECK_IN, now) == PAID

def test_no_refund_inside_48_hours():
    now = policy.check_in_moment(CHECK_IN) - timedelta(hours=47)
    assert policy.refund_for_cancellation("confirmed", PAID, CHECK_IN, now) == Decimal("0.00")

def test_unpaid_hold_can_be_cancelled_with_nothing_to_refund():
    now = policy.check_in_moment(CHECK_IN) - timedelta(days=10)
    assert policy.refund_for_cancellation("held", Decimal("0.00"), CHECK_IN, now) == Decimal("0.00")

def test_cannot_cancel_once_the_stay_has_started():
    now = policy.check_in_moment(CHECK_IN)
    with pytest.raises(policy.CancellationNotAllowed):
        policy.refund_for_cancellation("confirmed", PAID, CHECK_IN, now)

def test_cannot_cancel_twice():
    now = policy.check_in_moment(CHECK_IN) - timedelta(days=10)
    with pytest.raises(policy.CancellationNotAllowed):
        policy.refund_for_cancellation("cancelled", PAID, CHECK_IN, now)
