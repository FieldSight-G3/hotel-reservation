"""Keep every active reservation within its room type's guest capacity.

A check constraint can't read another table, so ``reservation_guests_within_capacity`` is
enforced by three constraint triggers:

- on reservations: a current or future held or confirmed reservation can't have more guests
  than its room holds;
- on room types: lowering ``max_guests`` can't leave a current or future active reservation
  over capacity;
- on rooms: moving a room to another type can't do that either.

Like the other two, the reservation trigger ignores stays that have already ended, so an ended
stay that was left over a lowered capacity can still be saved.

Each trigger locks the rows it reads, so two transactions can't each pass the check against
the other's old values. The errors are check violations, which Django raises as IntegrityError.
"""

from django.db import migrations

RESERVATION_TRIGGER = """
CREATE FUNCTION reservation_guests_within_capacity() RETURNS trigger AS $$
DECLARE
    capacity smallint;
BEGIN
    -- Lock the room (as the room block trigger does) and its room type, so neither can
    -- change under us until this transaction ends.
    SELECT room_type.max_guests INTO capacity
    FROM catalog_room room
    JOIN catalog_roomtype room_type ON room_type.id = room.room_type_id
    WHERE room.id = NEW.room_id
    FOR NO KEY UPDATE OF room FOR SHARE OF room_type;

    IF NEW.num_guests > capacity THEN
        RAISE EXCEPTION 'A reservation for % guests is over the room''s capacity of %.',
            NEW.num_guests, capacity
            USING ERRCODE = 'check_violation', CONSTRAINT = 'reservation_guests_within_capacity';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER reservation_guests_within_capacity
AFTER INSERT OR UPDATE OF room_id, check_out, num_guests, status ON reservations_reservation
FOR EACH ROW
WHEN (NEW.status IN ('held', 'confirmed') AND NEW.check_out > current_date)
EXECUTE FUNCTION reservation_guests_within_capacity();
"""

ROOM_TYPE_TRIGGER = """
CREATE FUNCTION roomtype_guests_within_capacity() RETURNS trigger AS $$
BEGIN
    -- Stays that have already ended don't matter: only today's and future ones.
    IF EXISTS (
        SELECT 1
        FROM reservations_reservation reservation
        JOIN catalog_room room ON room.id = reservation.room_id
        WHERE room.room_type_id = NEW.id
          AND reservation.status IN ('held', 'confirmed')
          AND reservation.check_out > current_date
          AND reservation.num_guests > NEW.max_guests
    ) THEN
        RAISE EXCEPTION 'A held or confirmed reservation has more than % guests.', NEW.max_guests
            USING ERRCODE = 'check_violation', CONSTRAINT = 'reservation_guests_within_capacity';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER roomtype_guests_within_capacity
AFTER UPDATE OF max_guests ON catalog_roomtype
FOR EACH ROW
WHEN (NEW.max_guests < OLD.max_guests)
EXECUTE FUNCTION roomtype_guests_within_capacity();
"""

ROOM_TRIGGER = """
CREATE FUNCTION room_guests_within_capacity() RETURNS trigger AS $$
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
          AND check_out > current_date
          AND num_guests > capacity
    ) THEN
        RAISE EXCEPTION 'Room % has a reservation for more than % guests.', NEW.number, capacity
            USING ERRCODE = 'check_violation', CONSTRAINT = 'reservation_guests_within_capacity';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER room_guests_within_capacity
AFTER UPDATE OF room_type_id ON catalog_room
FOR EACH ROW
WHEN (NEW.room_type_id IS DISTINCT FROM OLD.room_type_id)
EXECUTE FUNCTION room_guests_within_capacity();
"""

class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
        ("reservations", "0001_initial")
    ]

    operations = [
        migrations.RunSQL(
            RESERVATION_TRIGGER,
            reverse_sql="""
                DROP TRIGGER reservation_guests_within_capacity ON reservations_reservation;
                DROP FUNCTION reservation_guests_within_capacity();
            """
        ),
        migrations.RunSQL(
            ROOM_TYPE_TRIGGER,
            reverse_sql="""
                DROP TRIGGER roomtype_guests_within_capacity ON catalog_roomtype;
                DROP FUNCTION roomtype_guests_within_capacity();
            """
        ),
        migrations.RunSQL(
            ROOM_TRIGGER,
            reverse_sql="""
                DROP TRIGGER room_guests_within_capacity ON catalog_room;
                DROP FUNCTION room_guests_within_capacity();
            """
        )
    ]
