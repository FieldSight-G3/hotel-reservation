from datetime import UTC, date, datetime, timedelta

import pytest

from apps.reservations.hotel_time import check_in_moment, normal_refund_deadline


@pytest.fixture(autouse=True)
def hotel_in_chicago(settings):
    settings.TIME_ZONE = "America/Chicago"


def test_check_in_is_at_three_in_the_afternoon_hotel_time():
    assert check_in_moment(date(2027, 1, 5)) == datetime(2027, 1, 5, 21, 0, tzinfo=UTC)


def test_refund_deadline_is_48_hours_before_check_in():
    assert normal_refund_deadline(date(2027, 1, 5)) == datetime(2027, 1, 3, 21, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    "check_in, deadline",
    [
        # Clocks go forward on Sunday 14 March 2027 and back on Sunday 7 November 2027.
        (date(2027, 3, 15), datetime(2027, 3, 13, 20, 0, tzinfo=UTC)),
        (date(2027, 11, 8), datetime(2027, 11, 6, 21, 0, tzinfo=UTC)),
    ],
)
def test_refund_deadline_is_48_real_hours_across_a_daylight_saving_change(check_in, deadline):
    assert normal_refund_deadline(check_in) == deadline
    assert check_in_moment(check_in) - normal_refund_deadline(check_in) == timedelta(hours=48)
