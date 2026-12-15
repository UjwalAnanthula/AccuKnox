"""Signal receivers for the three Django Signals questions.

Each receiver listens to ``post_save`` for its own model only, and records
evidence that the matching management command (and the tests) inspect after
calling ``save()``.
"""

import threading
import time

from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Q1Record, Q2Record, Q3AuditLog, Q3Record

# ---------------------------------------------------------------------------
# Q1: synchronous or asynchronous?
# ---------------------------------------------------------------------------
# The receiver sleeps. If signals were asynchronous, save() would return right
# away and the caller's "after save()" event would come before the receiver
# finishes. If they are synchronous, save() blocks for the whole sleep.

Q1_RECEIVER_DELAY = 2  # seconds

# Shared timeline written to by both the caller and the receiver.
q1_events = []  # list of (label, time.perf_counter())


@receiver(post_save, sender=Q1Record)
def q1_slow_receiver(sender, instance, **kwargs):
    q1_events.append(("receiver: started", time.perf_counter()))
    time.sleep(Q1_RECEIVER_DELAY)
    q1_events.append(("receiver: finished", time.perf_counter()))


# ---------------------------------------------------------------------------
# Q2: same thread as the caller?
# ---------------------------------------------------------------------------
# threading.local() values are visible only in the thread that set them.
# The caller sets a value; if the receiver can read it, both are running in
# the same thread.

caller_context = threading.local()


@receiver(post_save, sender=Q2Record)
def q2_thread_receiver(sender, instance, **kwargs):
    # post_save hands the receiver the same object the caller saved, so the
    # caller can read these attributes back after save() returns.
    instance.receiver_thread_id = threading.get_ident()
    instance.receiver_thread_name = threading.current_thread().name
    instance.receiver_saw_local = getattr(caller_context, 'value', None)


# ---------------------------------------------------------------------------
# Q3: same database transaction as the caller?
# ---------------------------------------------------------------------------
# The receiver writes its own row. The caller then rolls back its transaction.
# If the receiver's row is rolled back too, it was in the caller's transaction.
# If the receiver had its own transaction, its row would have been committed
# and would survive.


@receiver(post_save, sender=Q3Record)
def q3_audit_receiver(sender, instance, created, **kwargs):
    conn = transaction.get_connection()
    instance.receiver_connection_id = id(conn)
    instance.receiver_in_atomic_block = conn.in_atomic_block
    if created:
        Q3AuditLog.objects.create(message=f'Q3Record #{instance.pk} created')
