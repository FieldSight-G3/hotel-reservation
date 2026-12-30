"""Sample data for demos and local development (issue #4, deliverable DEL-9).

Loads 8 room types, 29 rooms, 10 guest accounts and 34 reservations: past stays, a stay under
way, upcoming stays, cancellations, expired holds, one active hold and two modified stays (each
an original and its upgrade). Run it with::

    uv run python manage.py seed_demo_data --password <a password for the demo accounts>

Reservation dates are counted from today at the hotel, so the data always has a past and a
future. Every reservation obeys the database rules (no overlapping stays in a room, guests
within capacity, no stay inside a room block), so the seed also exercises them.

Running it again changes nothing. ``--reset`` replaces the demo reservations with fresh ones
dated from today. Payments come with the payments app (#7, #21), which adds its own section here.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.accounts.roles import Role, set_role
from apps.catalog.models import Amenity, Room, RoomBlock, RoomType
from apps.catalog.pricing import stay_price
from apps.reservations.hotel_time import hotel_today
from apps.reservations.models import Reservation

DEMO_DOMAIN = "willow.example"
GUEST_COUNT = 10
DEMO_BLOCK_REASON = "Demo: carpet replacement"

AMENITIES = [
    "Wi-Fi",
    "Air conditioning",
    "Coffee maker",
    "Work desk",
    "Bathtub",
    "Balcony",
    "Kitchenette",
    "Sofa bed",
]

ROOM_TYPES = [
    {
        "name": "Garden Queen",
        "description": "A quiet queen room facing the garden.",
        "max_guests": 2,
        "nightly_price": Decimal("129.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Coffee maker"],
        "rooms": ["101", "102", "103", "104", "105", "201", "202", "203"],
    },
    {
        "name": "Willow King",
        "description": "A king room with a desk and a view of the willows.",
        "max_guests": 2,
        "nightly_price": Decimal("169.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Coffee maker", "Work desk", "Bathtub"],
        "rooms": ["204", "205", "301", "302", "303", "304", "305", "401"],
    },
    {
        "name": "Family Suite",
        "description": "Two rooms, a kitchenette and a sofa bed. Sleeps four.",
        "max_guests": 4,
        "nightly_price": Decimal("259.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Balcony", "Kitchenette", "Sofa bed"],
        "rooms": ["402", "403", "404", "405"],
    },
    {
        "name": "Cozy Single",
        "description": "A snug room with a single bed and a desk, for one.",
        "max_guests": 1,
        "nightly_price": Decimal("89.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Work desk"],
        "rooms": ["106", "107"],
    },
    {
        "name": "Garden Twin",
        "description": "Two twin beds and a view of the garden.",
        "max_guests": 2,
        "nightly_price": Decimal("139.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Coffee maker"],
        "rooms": ["206", "207"],
    },
    {
        "name": "Balcony King",
        "description": "A king room with a bathtub and a private balcony.",
        "max_guests": 2,
        "nightly_price": Decimal("199.00"),
        "amenities": ["Wi-Fi", "Air conditioning", "Coffee maker", "Bathtub", "Balcony"],
        "rooms": ["306", "307"],
    },
    {
        "name": "Willow Studio",
        "description": "A studio with a kitchenette and a sofa bed. Sleeps three.",
        "max_guests": 3,
        "nightly_price": Decimal("219.00"),
        "amenities": [
            "Wi-Fi",
            "Air conditioning",
            "Coffee maker",
            "Work desk",
            "Kitchenette",
            "Sofa bed",
        ],
        "rooms": ["406", "407"],
    },
    {
        "name": "Penthouse Suite",
        "description": "The whole top floor, with a wide balcony. Sleeps six.",
        "max_guests": 6,
        "nightly_price": Decimal("429.00"),
        "amenities": [
            "Wi-Fi",
            "Air conditioning",
            "Coffee maker",
            "Bathtub",
            "Balcony",
            "Kitchenette",
            "Sofa bed",
        ],
        "rooms": ["501"],
    },
]

HELD, CONFIRMED = Reservation.Status.HELD, Reservation.Status.CONFIRMED
CANCELLED, EXPIRED = Reservation.Status.CANCELLED, Reservation.Status.EXPIRED


@dataclass(frozen=True)
class Stay:
    """One demo reservation. ``starts_in`` is days from today at the hotel; negative is past."""

    guest: int
    room: str
    starts_in: int
    nights: int
    guests: int
    status: str


STAYS = [
    # Past stays.
    Stay(1, "101", -40, 3, 2, CONFIRMED),
    Stay(2, "102", -35, 2, 1, CONFIRMED),
    Stay(3, "204", -30, 4, 2, CONFIRMED),
    Stay(4, "402", -28, 5, 4, CONFIRMED),
    Stay(5, "301", -21, 2, 2, CONFIRMED),
    Stay(6, "103", -14, 3, 2, CONFIRMED),
    Stay(7, "403", -12, 2, 3, CONFIRMED),
    Stay(8, "205", -10, 3, 1, CONFIRMED),
    Stay(9, "104", -7, 2, 2, CONFIRMED),
    Stay(10, "302", -5, 4, 2, CONFIRMED),
    # A stay under way: checked in yesterday.
    Stay(1, "404", -1, 3, 4, CONFIRMED),
    # Upcoming stays.
    Stay(2, "101", 3, 2, 2, CONFIRMED),
    Stay(3, "102", 5, 3, 1, CONFIRMED),
    Stay(4, "204", 7, 2, 2, CONFIRMED),
    Stay(5, "405", 10, 4, 3, CONFIRMED),
    Stay(6, "301", 12, 3, 2, CONFIRMED),
    Stay(7, "105", 14, 2, 2, CONFIRMED),
    Stay(8, "303", 18, 5, 2, CONFIRMED),
    Stay(9, "402", 21, 3, 4, CONFIRMED),
    Stay(10, "201", 25, 2, 1, CONFIRMED),
    Stay(1, "304", 30, 4, 2, CONFIRMED),
    Stay(2, "403", 40, 3, 4, CONFIRMED),
    Stay(3, "202", 45, 2, 2, CONFIRMED),
    # Cancelled. The first one shows that a cancelled stay frees its room for someone else.
    Stay(4, "101", 3, 2, 2, CANCELLED),
    Stay(5, "305", -20, 3, 2, CANCELLED),
    Stay(6, "401", 15, 2, 1, CANCELLED),
    Stay(7, "104", -3, 2, 2, CANCELLED),
    # Holds that ran out without payment, and one still waiting for payment.
    Stay(8, "203", 8, 2, 2, EXPIRED),
    Stay(9, "205", 9, 3, 2, EXPIRED),
    Stay(10, "401", 20, 3, 2, HELD),
]

#: Modified stays, as (original, upgrade) pairs. The upgrade replaces the original once it's paid.
MODIFIED = [
    # A paid upgrade to a dearer room and a longer stay.
    (Stay(8, "101", 50, 2, 2, CANCELLED), Stay(8, "204", 50, 3, 2, CONFIRMED)),
    # An upgrade still waiting for payment, so the original stands.
    (Stay(9, "102", 55, 2, 2, CONFIRMED), Stay(9, "402", 56, 3, 3, HELD)),
]

#: A room out of service for a few days, on dates with no stay in that room.
BLOCK = {"room": "302", "starts_in": 6, "days": 3}


def guest_email(number: int) -> str:
    """Return the email of demo guest ``number``, for example ``guest01@willow.example``."""
    return f"guest{number:02d}@{DEMO_DOMAIN}"


STAFF = [
    (f"manager@{DEMO_DOMAIN}", "Morgan", "Reyes", Role.MANAGER),
    (f"admin@{DEMO_DOMAIN}", "Alex", "Chen", Role.ADMIN),
]

GUEST_NAMES = [
    ("Ana", "Lima"),
    ("Ben", "Okafor"),
    ("Chloe", "Martin"),
    ("Dev", "Patel"),
    ("Emma", "Novak"),
    ("Felix", "Wong"),
    ("Grace", "Hall"),
    ("Hugo", "Silva"),
    ("Iris", "Berg"),
    ("Jon", "Park"),
]


@dataclass
class SeedReport:
    """What a run created, for the command to print."""

    room_types: int = 0
    rooms: int = 0
    accounts: int = 0
    reservations: int = 0
    reservations_skipped: bool = False


@transaction.atomic
def seed(password: str | None = None, *, reset: bool = False) -> SeedReport:
    """Load the demo data. Safe to run more than once.

    Args:
        password: Password for every demo account. Without one, accounts can't sign in with a
            password, and the manager and admin accounts aren't created.
        reset: Delete the demo guests' reservations and the demo block first, then create
            fresh ones dated from today.

    Returns:
        Counts of what was created.

    """
    report = SeedReport()
    rooms = _seed_catalog(report)
    guests = _seed_accounts(password, report)
    demo_reservations = Reservation.objects.filter(guest__in=guests.values())
    if reset:
        demo_reservations.delete()
        RoomBlock.objects.filter(reason=DEMO_BLOCK_REASON).delete()
    if demo_reservations.exists():
        report.reservations_skipped = True
    else:
        _seed_reservations(guests, rooms, report)
        _seed_block(rooms)
    return report


def _seed_catalog(report: SeedReport) -> dict[str, Room]:
    amenities = {name: Amenity.objects.get_or_create(name=name)[0] for name in AMENITIES}
    rooms = {}
    for spec in ROOM_TYPES:
        room_type, created = RoomType.objects.update_or_create(
            name=spec["name"],
            defaults={
                "description": spec["description"],
                "max_guests": spec["max_guests"],
                "nightly_price": spec["nightly_price"],
            },
        )
        report.room_types += created
        room_type.amenities.set(amenities[name] for name in spec["amenities"])
        for number in spec["rooms"]:
            room, created = Room.objects.update_or_create(
                number=number,
                defaults={"room_type": room_type, "floor": int(number[0]), "is_active": True},
            )
            report.rooms += created
            rooms[number] = room
    return rooms


def _seed_accounts(password: str | None, report: SeedReport) -> dict[int, object]:
    guests = {}
    for number, (first, last) in enumerate(GUEST_NAMES, start=1):
        guests[number] = _account(guest_email(number), first, last, Role.GUEST, password, report)
    if password:
        for email, first, last, role in STAFF:
            _account(email, first, last, role, password, report)
    return guests


def _account(email, first_name, last_name, role, password, report):
    user_model = get_user_model()
    user, created = user_model.objects.get_or_create(
        email=email, defaults={"first_name": first_name, "last_name": last_name}
    )
    if created:
        report.accounts += 1
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
    set_role(user, role)
    return user


def _seed_reservations(guests, rooms, report: SeedReport) -> None:
    for stay in STAYS:
        _create_stay(stay, guests, rooms, report)
    for original, upgrade in MODIFIED:
        replaced = _create_stay(original, guests, rooms, report)
        _create_stay(upgrade, guests, rooms, report, replaces=replaced)


def _create_stay(stay: Stay, guests, rooms, report: SeedReport, replaces=None) -> Reservation:
    room = rooms[stay.room]
    check_in = hotel_today() + timedelta(days=stay.starts_in)
    check_out = check_in + timedelta(days=stay.nights)
    now = timezone.now()
    expires = {HELD: now + timedelta(minutes=15), EXPIRED: now - timedelta(hours=1)}
    # An upgrade starts as a hold, and keeps its expiry time after it's paid.
    hold_expires_at = expires[HELD] if replaces else expires.get(stay.status)
    report.reservations += 1
    return Reservation.objects.create(
        guest=guests[stay.guest],
        room=room,
        check_in=check_in,
        check_out=check_out,
        num_guests=stay.guests,
        status=stay.status,
        hold_expires_at=hold_expires_at,
        total_price=stay_price(room.room_type, check_in, check_out),
        replaces=replaces,
    )


def _seed_block(rooms) -> None:
    start: date = hotel_today() + timedelta(days=BLOCK["starts_in"])
    RoomBlock.objects.create(
        room=rooms[BLOCK["room"]],
        start_date=start,
        end_date=start + timedelta(days=BLOCK["days"]),
        reason=DEMO_BLOCK_REASON,
    )
