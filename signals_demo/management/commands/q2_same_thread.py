"""Q2: Do Django signals run in the same thread as the caller?

Answer: YES. Signal.send() is a plain function call in the caller's thread.
Django doesn't start a thread, use a pool, or hand work to a queue. The
receiver runs in whatever thread called send() (here, via Model.save()).

Run:  python manage.py q2_same_thread
"""

import threading

from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from signals_demo import signals
from signals_demo.models import Q2Record


class Command(BaseCommand):
    help = 'Q2: proves Django signals run in the same thread as the caller.'

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('Q2 - Same thread as the caller?'))

        # ---- Proof 1: identical thread id --------------------------------
        caller_thread_id = threading.get_ident()
        caller_thread_name = threading.current_thread().name

        # ---- Proof 2: a thread-local value set by the caller is visible --
        # threading.local() is per thread: another thread would see nothing.
        signals.caller_context.value = 'secret set by the caller'

        obj = Q2Record.objects.create(name='main-thread')  # sends post_save

        self.stdout.write(f'\n  caller   thread: {caller_thread_name:<12} id={caller_thread_id}')
        self.stdout.write(f'  receiver thread: {obj.receiver_thread_name:<12} id={obj.receiver_thread_id}')
        self.stdout.write(f'  receiver read caller\'s thread-local: {obj.receiver_saw_local!r}\n')

        self._check(obj.receiver_thread_id == caller_thread_id,
                    'receiver thread id == caller thread id')
        self._check(obj.receiver_saw_local == 'secret set by the caller',
                    "receiver could read the caller's threading.local() value")

        # ---- Proof 3: the receiver runs in whichever thread calls save() ---
        # Save from a separate worker thread. If Django had its own dispatcher
        # thread, the receiver would report that thread's id. It reports the
        # worker's id instead.
        result = {}

        def worker():
            signals.caller_context.value = 'secret set by the worker'
            try:
                rec = Q2Record.objects.create(name='worker-thread')
                result.update(
                    caller_id=threading.get_ident(),
                    receiver_id=rec.receiver_thread_id,
                    receiver_name=rec.receiver_thread_name,
                    receiver_saw_local=rec.receiver_saw_local,
                )
            finally:
                connection.close()  # each thread has its own DB connection

        t = threading.Thread(target=worker, name='WorkerThread')
        t.start()
        t.join()

        self.stdout.write(
            f'\n  worker   thread: {"WorkerThread":<12} id={result["caller_id"]}'
        )
        self.stdout.write(
            f'  receiver thread: {result["receiver_name"]:<12} id={result["receiver_id"]}'
        )
        self.stdout.write(f'  receiver read worker\'s thread-local: {result["receiver_saw_local"]!r}\n')

        self._check(result['receiver_id'] == result['caller_id'] != caller_thread_id,
                    'when saved from a worker thread, the receiver ran in that worker thread')
        self._check(result['receiver_saw_local'] == 'secret set by the worker',
                    "receiver saw the worker's thread-local, not the main thread's")

        self.stdout.write(self.style.SUCCESS(
            '\nVERDICT: Django signals run in the SAME THREAD as the caller.'
        ))

    def _check(self, condition, message):
        if not condition:
            raise CommandError(f'FAILED: {message}')
        self.stdout.write(self.style.SUCCESS(f'  PASS  {message}'))
