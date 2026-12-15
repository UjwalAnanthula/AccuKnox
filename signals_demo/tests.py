import io
import threading
import time
from unittest import mock

from django.core.management import call_command
from django.db import connection, transaction
from django.db.models.signals import post_save
from django.test import TestCase, TransactionTestCase

from . import signals
from .models import Q1Record, Q2Record, Q3AuditLog, Q3Record

FAST_DELAY = 0.3  # shorter receiver sleep so the test suite stays quick


@mock.patch.object(signals, 'Q1_RECEIVER_DELAY', FAST_DELAY)
class Q1SynchronousTests(TestCase):
    def setUp(self):
        signals.q1_events.clear()

    def test_save_blocks_until_receiver_finishes(self):
        start = time.perf_counter()
        Q1Record.objects.create(name='x')
        elapsed = time.perf_counter() - start
        self.assertGreaterEqual(elapsed, FAST_DELAY)

    def test_receiver_finishes_before_save_returns(self):
        Q1Record.objects.create(name='x')
        signals.q1_events.append(('caller: save() returned', time.perf_counter()))
        self.assertEqual(
            [label for label, _ in signals.q1_events],
            ['receiver: started', 'receiver: finished', 'caller: save() returned'],
        )

    def test_receiver_exception_propagates_to_caller(self):
        def boom(sender, **kwargs):
            raise RuntimeError('from receiver')

        post_save.connect(boom, sender=Q1Record, dispatch_uid='test-boom')
        self.addCleanup(post_save.disconnect, sender=Q1Record, dispatch_uid='test-boom')
        with self.assertRaisesMessage(RuntimeError, 'from receiver'):
            Q1Record.objects.create(name='x')


class Q2SameThreadTests(TransactionTestCase):
    def test_receiver_runs_in_caller_thread(self):
        obj = Q2Record.objects.create(name='x')
        self.assertEqual(obj.receiver_thread_id, threading.get_ident())

    def test_receiver_sees_callers_thread_local(self):
        signals.caller_context.value = 'from caller'
        self.addCleanup(delattr, signals.caller_context, 'value')
        obj = Q2Record.objects.create(name='x')
        self.assertEqual(obj.receiver_saw_local, 'from caller')

    def test_receiver_follows_the_calling_thread(self):
        result = {}

        def worker():
            try:
                rec = Q2Record.objects.create(name='worker')
                result['caller'] = threading.get_ident()
                result['receiver'] = rec.receiver_thread_id
            finally:
                connection.close()

        t = threading.Thread(target=worker)
        t.start()
        t.join()
        self.assertEqual(result['receiver'], result['caller'])
        self.assertNotEqual(result['receiver'], threading.get_ident())


class Q3SameTransactionTests(TransactionTestCase):
    # TransactionTestCase, not TestCase: TestCase wraps each test in its own
    # transaction, which would hide what we're trying to observe.

    def test_receiver_write_is_rolled_back_with_caller(self):
        with self.assertRaises(ZeroDivisionError):
            with transaction.atomic():
                Q3Record.objects.create(name='x')
                self.assertEqual(Q3AuditLog.objects.count(), 1)  # receiver wrote it
                1 / 0  # caller fails -> rollback

        self.assertEqual(Q3Record.objects.count(), 0)
        self.assertEqual(Q3AuditLog.objects.count(), 0)  # receiver's write undone too

    def test_receiver_write_is_committed_with_caller(self):
        with transaction.atomic():
            Q3Record.objects.create(name='x')
        self.assertEqual(Q3AuditLog.objects.count(), 1)

    def test_receiver_runs_inside_callers_atomic_block_and_connection(self):
        with transaction.atomic():
            caller_conn = transaction.get_connection()
            obj = Q3Record.objects.create(name='x')
        self.assertTrue(obj.receiver_in_atomic_block)
        self.assertEqual(obj.receiver_connection_id, id(caller_conn))

    def test_no_caller_transaction_means_receiver_is_in_autocommit(self):
        # With no atomic() block open (Django's default autocommit mode),
        # there is no transaction to share.
        obj = Q3Record.objects.create(name='x')
        self.assertFalse(obj.receiver_in_atomic_block)


@mock.patch.object(signals, 'Q1_RECEIVER_DELAY', FAST_DELAY)
class ManagementCommandTests(TransactionTestCase):
    """Each demo command raises CommandError if any of its checks fail."""

    def run_command(self, name):
        out = io.StringIO()
        call_command(name, stdout=out)
        return out.getvalue()

    def test_q1_command(self):
        self.assertIn('SYNCHRONOUSLY', self.run_command('q1_synchronous'))

    def test_q2_command(self):
        self.assertIn('SAME THREAD', self.run_command('q2_same_thread'))

    def test_q3_command(self):
        self.assertIn('SAME DATABASE TRANSACTION', self.run_command('q3_same_transaction'))
