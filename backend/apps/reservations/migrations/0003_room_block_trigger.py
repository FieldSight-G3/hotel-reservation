"""Keep room blocks and active reservations from overlapping (``roomblock_reservation_no_overlap``).

An exclusion constraint only compares rows of one table, so this rule is two constraint
triggers: one rejects a block over a held or confirmed reservation, the other a held or
confirmed reservation inside a block. Dates are compared as ``[)`` ranges, so a block may start
on the day a guest checks out.

Each trigger first locks the room's row. A block and a reservation for the same room then wait
for each other instead of both passing the check at once. ``FOR NO KEY UPDATE`` is used rather
than ``FOR UPDATE`` because it doesn't conflict with the key-share lock that the foreign key
check takes when a row for that room is inserted; ``FOR UPDATE`` would let two inserts for the
same room deadlock. The errors are exclusion violations, which Django raises as IntegrityError.
"""

from django.db import migrations

ROOM_BLOCK_TRIGGER = """
CREATE FUNCTION roomblock_no_active_reservation() RETURNS trigger AS $$
BEGIN
    PERFORM 1 FROM catalog_room WHERE id = NEW.room_id FOR NO KEY UPDATE;

    IF EXISTS (
        SELECT 1
        FROM reservations_reservation
        WHERE room_id = NEW.room_id
          AND status IN ('held', 'confirmed')
          AND daterange(check_in, check_out, '[)') && daterange(NEW.start_date, NEW.end_date, '[)')
    ) THEN
        RAISE EXCEPTION 'The room has a held or confirmed reservation in that period.'
            USING ERRCODE = 'exclusion_violation', CONSTRAINT = 'roomblock_reservation_no_overlap';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER roomblock_reservation_no_overlap
AFTER INSERT OR UPDATE OF room_id, start_date, end_date ON catalog_roomblock
FOR EACH ROW
EXECUTE FUNCTION roomblock_no_active_reservation();
"""

RESERVATION_TRIGGER = """
CREATE FUNCTION reservation_outside_room_blocks() RETURNS trigger AS $$
BEGIN
    PERFORM 1 FROM catalog_room WHERE id = NEW.room_id FOR NO KEY UPDATE;

    IF EXISTS (
        SELECT 1
        FROM catalog_roomblock
        WHERE room_id = NEW.room_id
          AND daterange(start_date, end_date, '[)') && daterange(NEW.check_in, NEW.check_out, '[)')
    ) THEN
        RAISE EXCEPTION 'The room is blocked for part of that stay.'
            USING ERRCODE = 'exclusion_violation', CONSTRAINT = 'roomblock_reservation_no_overlap';
    END IF;
    RETURN NULL;
END;
$$ LANGUAGE plpgsql;

CREATE CONSTRAINT TRIGGER roomblock_reservation_no_overlap
AFTER INSERT OR UPDATE OF room_id, check_in, check_out, status ON reservations_reservation
FOR EACH ROW
WHEN (NEW.status IN ('held', 'confirmed'))
EXECUTE FUNCTION reservation_outside_room_blocks();
"""

class Migration(migrations.Migration):
    dependencies = [
        ("catalog", "0001_initial"),
        ("reservations", "0002_capacity_trigger")
    ]

    operations = [
        migrations.RunSQL(
            ROOM_BLOCK_TRIGGER,
            reverse_sql="""
                DROP TRIGGER roomblock_reservation_no_overlap ON catalog_roomblock;
                DROP FUNCTION roomblock_no_active_reservation();
            """
        ),
        migrations.RunSQL(
            RESERVATION_TRIGGER,
            reverse_sql="""
                DROP TRIGGER roomblock_reservation_no_overlap ON reservations_reservation;
                DROP FUNCTION reservation_outside_room_blocks();
            """
        )
    ]
