from datetime import date
from decimal import Decimal

from apps.catalog.models import RoomType
from apps.catalog.pricing import stay_price


def test_stay_price_is_nightly_rate_times_nights():
    room_type = RoomType(name="Suite", max_guests=4, nightly_price=Decimal("180.50"))
    assert stay_price(room_type, date(2027, 1, 5), date(2027, 1, 8)) == Decimal("541.50")


def test_one_night_costs_the_nightly_rate():
    room_type = RoomType(name="Double", max_guests=2, nightly_price=Decimal("120.00"))
    assert stay_price(room_type, date(2027, 1, 31), date(2027, 2, 1)) == Decimal("120.00")
