"""Make the capacity triggers decide which stays have ended by the hotel's date.

Django runs Postgres sessions in UTC, so ``current_date`` in the triggers from
``0002_capacity_trigger`` was the UTC date. ``Reservation.clean`` and the availability service use
the hotel's date (``settings.TIME_ZONE``), so for several hours each evening the two disagreed
about whether a stay checking out today had ended.

``hotel_date()`` returns the date in the hotel's time zone, and the three capacity triggers now
use it in place of ``current_date``. It takes an optional moment so tests can check it against
Django at chosen times. If the hotel's time zone ever changes, change it here too: a test compares
the two.
"""

from django.db import migrations

HOTEL_DATE_FUNCTION = """
CREATE FUNCTION hotel_date(at timestamptz DEFAULT now()) RETURNS date AS $$
    SELECT (at AT TIME ZONE 'America/Chicago')::date;
$$ LANGUAGE sql STABLE;
"""

# {today} is hotel_date() going forwards and current_date when reversing to 0002's triggers.
RESERVATION_TRIGGER = """
DROP TRIGGER reservation_guests_within_capacity ON reservations_reservation;

CREATE CONSTRAINT TRIGGER reservation_guests_within_capacity
AFTER INSERT OR UPDATE OF room_id, check_out, num_guests, status ON reservations_reservation
FOR EACH ROW
WHEN (NEW.status IN ('held', 'confirmed') AND NEW.check_out > {today})
EXECUTE FUNCTION reservation_guests_within_capacity();
"""

ROOM_TYPE_FUNCTION = """
CREATE OR REPLACE FUNCTION roomtype_guests_within_capacity() RETURNS trigger AS $$
BEGIN
    -- Stays that have already ended don't matter: only today's and future ones.
    IF EXISTS (
        SELECT 1
        FROM reservations_reservation reservation
        JOIN catalog_room room ON room.id = reservation.room_id
        WHERE room.room_type_id = NEW.id
          AND reservation.status IN ('held', 'confirmed')
          AND reservation.check_out > {today}
          AND reservation.num_guests > NEW.max_guests
    ) THEN
        RAISE EXCEPTION 'A held or confirmed reservation has more than % guests.', NEW.max_guests
            USING ERRCODE = 'check_violation', CONSTRAINT = 'reservation_guests_within_capacity';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""

ROOM_FUNCTION = """
CREATE OR REPLACE FUNCTION room_guests_within_capacity() RETURNS trigger AS $$
DECLARE
    capacity smallint;
BEGIN
    -- Lock the new room type so its capacity can't be lowered until this transaction ends.
    SELECT max_guests INTO capacity
    FROM catalog_roomtype
    WHERE id = NEW.room_type_id
    FOR SHARE;

    IF EXISTS (
        SELECT 1
        FROM reservations_reservation
        WHERE room_id = NEW.id
          AND status IN ('held', 'confirmed')
          AND check_out > {today}
          AND num_guests > capacity
    ) THEN
        RAISE EXCEPTION 'Room % has a reservation for more than % guests.', NEW.number, capacity
            USING ERRCODE = 'check_violation', CONSTRAINT = 'reservation_guests_within_capacity';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;
"""

CAPACITY_TRIGGERS = [RESERVATION_TRIGGER, ROOM_TYPE_FUNCTION, ROOM_FUNCTION]

def using(today: str) -> str:
    """Return the capacity trigger SQL with ``today`` as the expression for today's date."""
    return "\n".join(sql.format(today=today) for sql in CAPACITY_TRIGGERS)

class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0003_room_block_trigger")
    ]

    operations = [
        migrations.RunSQL(HOTEL_DATE_FUNCTION, reverse_sql="DROP FUNCTION hotel_date;"),
        migrations.RunSQL(using("hotel_date()"), reverse_sql=using("current_date"))
    ]
