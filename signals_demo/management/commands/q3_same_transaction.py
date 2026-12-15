"""Q3: By default, do Django signals run in the same database transaction as the caller?

Answer: YES. The receiver runs in the caller's thread (see Q2), and Django
gives each thread one connection per database alias. So the receiver's queries
go through the caller's connection, inside whatever transaction the caller has
open. If the caller rolls back, the receiver's writes are rolled back too.

(If the caller has no transaction open, i.e. Django's default autocommit, each
query commits on its own and there is no shared transaction. The receiver
still uses the caller's connection. Use transaction.on_commit() inside a
receiver to run something only after the caller commits.)

Run:  python manage.py q3_same_transaction
"""

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from signals_demo.models import Q3AuditLog, Q3Record


class ForcedRollback(Exception):
    """Raised on purpose to make transaction.atomic() roll back."""


class Command(BaseCommand):
    help = 'Q3: proves Django signals run in the same DB transaction as the caller.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('Q3 - Same database transaction as the caller?'))

        records_before = Q3Record.objects.count()
        logs_before = Q3AuditLog.objects.count()

        try:
            with transaction.atomic():  # the caller's transaction
                caller_conn = transaction.get_connection()

                # post_save fires -> the receiver INSERTs a Q3AuditLog row
                obj = Q3Record.objects.create(name='will be rolled back')

                records_inside = Q3Record.objects.count() - records_before
                logs_inside = Q3AuditLog.objects.count() - logs_before
                self.stdout.write('\nInside the caller\'s transaction.atomic() block:')
                self.stdout.write(f'  new Q3Record rows (caller wrote):    {records_inside}')
                self.stdout.write(f'  new Q3AuditLog rows (receiver wrote): {logs_inside}')
                self.stdout.write(f'  receiver saw in_atomic_block = {obj.receiver_in_atomic_block}')
                self.stdout.write(
                    f'  receiver used the caller\'s connection object = '
                    f'{obj.receiver_connection_id == id(caller_conn)}'
                )

                # The caller now fails -> its whole transaction is rolled back.
                raise ForcedRollback
        except ForcedRollback:
            pass

        records_after = Q3Record.objects.count() - records_before
        logs_after = Q3AuditLog.objects.count() - logs_before
        self.stdout.write('\nAfter the caller\'s transaction was ROLLED BACK:')
        self.stdout.write(f'  new Q3Record rows:   {records_after}')
        self.stdout.write(f'  new Q3AuditLog rows: {logs_after}\n')

        self._check(records_inside == 1 and logs_inside == 1,
                    'inside the block, both the caller and the receiver had written a row')
        self._check(obj.receiver_in_atomic_block is True,
                    "receiver ran inside the caller's atomic block")
        self._check(obj.receiver_connection_id == id(caller_conn),
                    "receiver used the caller's DB connection")
        self._check(records_after == 0,
                    "the caller's row was rolled back (sanity check)")
        self._check(logs_after == 0,
                    "the RECEIVER's row was rolled back too, so it was in the caller's transaction")

        self.stdout.write(self.style.SUCCESS(
            "\nVERDICT: Django signals run in the SAME DATABASE TRANSACTION as the caller."
        ))

    def _check(self, condition, message):
        if not condition:
            raise CommandError(f'FAILED: {message}')
        self.stdout.write(self.style.SUCCESS(f'  PASS  {message}'))
