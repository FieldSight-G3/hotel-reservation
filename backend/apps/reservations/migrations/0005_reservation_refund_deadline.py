"""Store each reservation's full refund deadline.

Existing reservations get the normal deadline, 48 hours before 15:00 hotel time on check-in.
Then each reservation in a chain of upgrades gets the earliest deadline of itself and every
reservation before it in the chain, as ``Reservation.save`` would have set them.
"""

from django.db import migrations, models

FILL_IN_DEADLINES = """
UPDATE reservations_reservation
SET refund_deadline =
    ((check_in + time '15:00') AT TIME ZONE 'America/Chicago') - interval '48 hours';

-- Walk each chain of upgrades from its first reservation, carrying the earliest deadline down.
WITH RECURSIVE chain(id, deadline) AS (
    SELECT id, refund_deadline
    FROM reservations_reservation
    WHERE replaces_id IS NULL
    UNION ALL
    SELECT upgrade.id, LEAST(upgrade.refund_deadline, chain.deadline)
    FROM reservations_reservation upgrade
    JOIN chain ON upgrade.replaces_id = chain.id
)
UPDATE reservations_reservation reservation
SET refund_deadline = chain.deadline
FROM chain
WHERE reservation.id = chain.id AND reservation.refund_deadline <> chain.deadline;

-- Run the foreign key checks these updates queued now, or the ALTER TABLE below can't run.
SET CONSTRAINTS ALL IMMEDIATE;
"""

class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0004_hotel_date_triggers")
    ]

    operations = [
        migrations.AddField(
            model_name="reservation",
            name="refund_deadline",
            field=models.DateTimeField(blank=True, null=True)
        ),
        migrations.RunSQL(FILL_IN_DEADLINES, reverse_sql=migrations.RunSQL.noop),
        migrations.AlterField(
            model_name="reservation",
            name="refund_deadline",
            field=models.DateTimeField(blank=True)
        )
    ]
