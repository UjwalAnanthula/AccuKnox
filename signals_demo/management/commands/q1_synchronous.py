"""Q1: By default, are Django signals executed synchronously or asynchronously?

Answer: SYNCHRONOUSLY. Signal.send() calls every connected receiver one after
another, inline, and only returns once they have all finished. So the code that
triggered the signal (here, Model.save()) is blocked while the receivers run.

Run:  python manage.py q1_synchronous
"""

import time

from django.core.management.base import BaseCommand, CommandError
from django.db.models.signals import post_save

from signals_demo import signals
from signals_demo.models import Q1Record


class Command(BaseCommand):
    help = 'Q1: proves Django signals run synchronously by default.'

    def handle(self, *args, **options):
        delay = signals.Q1_RECEIVER_DELAY
        self.stdout.write(self.style.MIGRATE_HEADING(
            f'Q1 - Synchronous or asynchronous?  (receiver sleeps {delay}s)'
        ))

        # ---- Proof 1 + 2: timing and order of events ---------------------
        signals.q1_events.clear()
        start = time.perf_counter()
        signals.q1_events.append(('caller:   calling save()', time.perf_counter()))

        Q1Record.objects.create(name='sync-check')  # sends post_save

        signals.q1_events.append(('caller:   save() returned', time.perf_counter()))
        elapsed = time.perf_counter() - start

        self.stdout.write('\nTimeline:')
        for label, ts in signals.q1_events:
            self.stdout.write(f'  +{ts - start:5.2f}s  {label}')
        self.stdout.write(f'\nsave() blocked the caller for {elapsed:.2f}s')

        order = [label for label, _ in signals.q1_events]
        expected_order = [
            'caller:   calling save()',
            'receiver: started',
            'receiver: finished',
            'caller:   save() returned',
        ]
        self._check(elapsed >= delay,
                    f'caller waited >= {delay}s, so it waited for the receiver to finish')
        self._check(order == expected_order,
                    'the receiver started AND finished before save() returned to the caller')

        # ---- Proof 3: an exception in the receiver reaches the caller -----
        # A queued/background receiver could not raise into the caller's
        # try/except. An inline (synchronous) one can.
        def exploding_receiver(sender, **kwargs):
            raise RuntimeError('raised inside the signal receiver')

        post_save.connect(exploding_receiver, sender=Q1Record, dispatch_uid='q1-boom')
        caught = None
        try:
            Q1Record.objects.create(name='boom')
        except RuntimeError as exc:
            caught = exc
        finally:
            post_save.disconnect(sender=Q1Record, dispatch_uid='q1-boom')

        self.stdout.write(f'\nCaller caught from receiver: {caught!r}')
        self._check(caught is not None,
                    "the receiver's exception was raised in the caller's own call stack")

        self.stdout.write(self.style.SUCCESS(
            '\nVERDICT: Django signals are executed SYNCHRONOUSLY by default.'
        ))

    def _check(self, condition, message):
        if not condition:
            raise CommandError(f'FAILED: {message}')
        self.stdout.write(self.style.SUCCESS(f'  PASS  {message}'))
