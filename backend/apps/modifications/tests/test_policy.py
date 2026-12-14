from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.cancellations.policy import check_in_moment
from apps.modifications import policy

CHECK_IN = date(2027, 1, 5)
PAID = Decimal("540.00")
WEEK_BEFORE = check_in_moment(CHECK_IN) - timedelta(days=7)

def test_dearer_stay_charges_the_difference():
    difference = policy.price_difference(PAID, Decimal("600.00"), CHECK_IN, WEEK_BEFORE)
    assert difference == Decimal("60.00")

def test_cheaper_stay_refunds_the_difference_with_enough_notice():
    difference = policy.price_difference(PAID, Decimal("450.00"), CHECK_IN, WEEK_BEFORE)
    assert difference == Decimal("-90.00")

def test_cheaper_stay_refunds_nothing_inside_48_hours():
    now = check_in_moment(CHECK_IN) - timedelta(hours=47)
    assert policy.price_difference(PAID, Decimal("450.00"), CHECK_IN, now) == Decimal("0.00")

def test_cannot_change_a_stay_that_has_started_or_is_not_confirmed():
    with pytest.raises(policy.ModificationNotAllowed):
        policy.ensure_modifiable("confirmed", CHECK_IN, check_in_moment(CHECK_IN))
    with pytest.raises(policy.ModificationNotAllowed):
        policy.ensure_modifiable("cancelled", CHECK_IN, WEEK_BEFORE)

def test_new_stay_must_have_valid_dates_and_fit_the_room():
    today = date(2027, 1, 1)
    policy.validate_stay(date(2027, 1, 5), date(2027, 1, 8), 2, 2, today)
    with pytest.raises(policy.InvalidStay, match="after check-in"):
        policy.validate_stay(date(2027, 1, 8), date(2027, 1, 8), 2, 2, today)
    with pytest.raises(policy.InvalidStay, match="at most 2 guests"):
        policy.validate_stay(date(2027, 1, 5), date(2027, 1, 8), 3, 2, today)
