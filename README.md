# AccuKnox – Django Trainee Assignment

A Django project that answers the three **Django Signals** questions, each with a runnable proof, and implements the **Rectangle** custom class.

| Topic | Answer | Proof (run it) | Code |
|---|---|---|---|
| Q1: Sync or async? | **Synchronous** | `python manage.py q1_synchronous` | [q1_synchronous.py](signals_demo/management/commands/q1_synchronous.py) |
| Q2: Same thread as caller? | **Yes** | `python manage.py q2_same_thread` | [q2_same_thread.py](signals_demo/management/commands/q2_same_thread.py) |
| Q3: Same DB transaction as caller? | **Yes** | `python manage.py q3_same_transaction` | [q3_same_transaction.py](signals_demo/management/commands/q3_same_transaction.py) |
| Rectangle class | n/a | `python manage.py rectangle_demo` | [rectangle.py](shapes/rectangle.py) |

The signal receivers are in [signals_demo/signals.py](signals_demo/signals.py). They're connected in [`SignalsDemoConfig.ready()`](signals_demo/apps.py).

## Setup

```bash
git clone https://github.com/UjwalAnanthula/AccuKnox.git
cd AccuKnox
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate

python manage.py q1_synchronous
python manage.py q2_same_thread
python manage.py q3_same_transaction
python manage.py rectangle_demo

python manage.py test          # 20 tests covering all four answers
```

Tested with Python 3.14 and Django 5.2 LTS and 6.1.

## Project layout

```
accuknox/                  Django project (settings, urls)
signals_demo/              Django Signals: Questions 1-3
  models.py                One model per question (Q1Record, Q2Record, Q3Record, Q3AuditLog)
  signals.py               post_save receivers that record evidence
  apps.py                  ready() connects the receivers
  management/commands/     q1_synchronous, q2_same_thread, q3_same_transaction
  tests.py                 The same proofs as unit tests
shapes/                    Custom Classes in Python
  rectangle.py             Rectangle class
  management/commands/     rectangle_demo
  tests.py
```

Each question has its own model, so a receiver fires only for its own experiment. Every command raises `CommandError` if any of its checks fail. A command that prints its `VERDICT` line passed all its checks.

---

## Question 1: Are Django signals executed synchronously or asynchronously by default?

**Synchronously.** `Signal.send()` loops over the connected receivers and calls each one directly. It returns only after the last one has finished. The code that sent the signal (e.g. `Model.save()` for `post_save`) is blocked the whole time.

**How the code proves it.** The `post_save` receiver for `Q1Record` sleeps for 2 seconds:

```python
# signals_demo/signals.py
@receiver(post_save, sender=Q1Record)
def q1_slow_receiver(sender, instance, **kwargs):
    q1_events.append(("receiver: started", time.perf_counter()))
    time.sleep(Q1_RECEIVER_DELAY)          # 2 seconds
    q1_events.append(("receiver: finished", time.perf_counter()))
```

```python
# signals_demo/management/commands/q1_synchronous.py
start = time.perf_counter()
Q1Record.objects.create(name="sync-check")      # sends post_save
elapsed = time.perf_counter() - start           # ~2.0s, not ~0.0s
```

Three independent pieces of evidence:
1. **Timing.** `save()` takes about 2 s. An asynchronous signal would return almost immediately.
2. **Ordering.** The shared timeline is always *caller starts → receiver starts → receiver finishes → caller continues*. The caller never gets ahead of the receiver.
3. **Exceptions propagate.** A receiver that raises `RuntimeError` makes `save()` raise it in the caller's own `try/except`. A background or queued receiver couldn't raise into the caller's call stack.

```
Timeline:
  + 0.00s  caller:   calling save()
  + 0.01s  receiver: started
  + 2.01s  receiver: finished
  + 2.01s  caller:   save() returned

save() blocked the caller for 2.01s
Caller caught from receiver: RuntimeError('raised inside the signal receiver')
VERDICT: Django signals are executed SYNCHRONOUSLY by default.
```

> Django 5.0+ also accepts `async def` receivers and adds `Signal.asend()`. Even then, a plain `send()` waits for every receiver, async ones included, before it returns. To do work in the background you must hand it off yourself, e.g. to Celery or a thread.

---

## Question 2: Do Django signals run in the same thread as the caller?

**Yes.** `send()` is an ordinary function call. Django doesn't start a thread or use a pool or a queue, so the receiver runs in the caller's thread.

**How the code proves it.**

```python
# signals_demo/signals.py
caller_context = threading.local()     # values are visible only in the thread that set them

@receiver(post_save, sender=Q2Record)
def q2_thread_receiver(sender, instance, **kwargs):
    instance.receiver_thread_id = threading.get_ident()
    instance.receiver_saw_local = getattr(caller_context, "value", None)
```

```python
# signals_demo/management/commands/q2_same_thread.py
signals.caller_context.value = "secret set by the caller"
obj = Q2Record.objects.create(name="main-thread")

obj.receiver_thread_id == threading.get_ident()        # True
obj.receiver_saw_local == "secret set by the caller"   # True
```

1. **Same thread id.** The receiver's `threading.get_ident()` matches the caller's.
2. **`threading.local()` is shared.** The receiver can read a thread-local value the caller set. A receiver in another thread would see nothing.
3. **The receiver runs in whichever thread calls `save()`.** The same `save()` run from a new `WorkerThread` makes the receiver report the worker's id, not the main thread's. So Django has no dedicated dispatcher thread.

```
  caller   thread: MainThread   id=20972
  receiver thread: MainThread   id=20972
  receiver read caller's thread-local: 'secret set by the caller'

  worker   thread: WorkerThread id=12816
  receiver thread: WorkerThread id=12816
  receiver read worker's thread-local: 'secret set by the worker'

VERDICT: Django signals run in the SAME THREAD as the caller.
```

---

## Question 3: By default, do Django signals run in the same database transaction as the caller?

**Yes.** The receiver runs in the caller's thread (Q2), and Django uses one connection per database alias per thread. So the receiver's queries go through the caller's connection and join any transaction the caller has open. If the caller rolls back, the receiver's writes roll back with it.

**How the code proves it.** The `post_save` receiver for `Q3Record` writes its own row, a `Q3AuditLog`. The caller saves a `Q3Record` inside `transaction.atomic()` and then raises an exception to force a rollback.

```python
# signals_demo/signals.py
@receiver(post_save, sender=Q3Record)
def q3_audit_receiver(sender, instance, created, **kwargs):
    conn = transaction.get_connection()
    instance.receiver_connection_id = id(conn)
    instance.receiver_in_atomic_block = conn.in_atomic_block
    if created:
        Q3AuditLog.objects.create(message=f"Q3Record #{instance.pk} created")
```

```python
# signals_demo/management/commands/q3_same_transaction.py
try:
    with transaction.atomic():
        obj = Q3Record.objects.create(name="will be rolled back")  # receiver writes Q3AuditLog
        # here: 1 new Q3Record, 1 new Q3AuditLog
        raise ForcedRollback
except ForcedRollback:
    pass
# after: 0 new Q3Record, 0 new Q3AuditLog  <- the receiver's row is gone too
```

If the receiver had its own transaction, or simply autocommitted, its `Q3AuditLog` row would already be committed and would survive the caller's rollback. It doesn't survive, so the receiver's write was part of the caller's transaction. The receiver also reports `in_atomic_block = True` and the same connection object as the caller.

```
Inside the caller's transaction.atomic() block:
  new Q3Record rows (caller wrote):    1
  new Q3AuditLog rows (receiver wrote): 1
  receiver saw in_atomic_block = True
  receiver used the caller's connection object = True

After the caller's transaction was ROLLED BACK:
  new Q3Record rows:   0
  new Q3AuditLog rows: 0

VERDICT: Django signals run in the SAME DATABASE TRANSACTION as the caller.
```

> Django's default mode is autocommit. If the caller hasn't opened a transaction (no `atomic()`, no `ATOMIC_REQUESTS`), each query commits on its own and there is nothing to share. The receiver simply joins whatever transaction the caller has open. To run side effects (emails, tasks) only after the caller commits, use `transaction.on_commit()` inside the receiver.

---

## Custom Classes in Python: `Rectangle`

[shapes/rectangle.py](shapes/rectangle.py):

```python
class Rectangle:
    def __init__(self, length: int, width: int) -> None:
        self.length = self._validate('length', length)
        self.width = self._validate('width', width)

    @staticmethod
    def _validate(name: str, value: int) -> int:
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f'{name} must be an int, got {type(value).__name__}')
        if value < 0:
            raise ValueError(f'{name} must be non-negative, got {value}')
        return value

    def __iter__(self):
        yield {'length': self.length}
        yield {'width': self.width}
```

```python
>>> rect = Rectangle(10, 5)
>>> for item in rect:
...     print(item)
{'length': 10}
{'width': 5}
>>> list(rect)
[{'length': 10}, {'width': 5}]
```

- `length` and `width` are both required. Anything that isn't an `int` raises `TypeError`, including `bool`, which Python treats as a subclass of `int`. Negative values raise `ValueError`.
- `__iter__` is a generator, so iteration yields `{'length': ...}` first, then `{'width': ...}`. Each `for` loop gets a new iterator, so a `Rectangle` can be iterated any number of times.
