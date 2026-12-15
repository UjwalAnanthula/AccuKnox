from django.db import models

# One model per question, so each question's receiver only fires for its own
# demo and the three experiments can't interfere with each other.


class Q1Record(models.Model):
    """Q1: its post_save receiver is deliberately slow (it sleeps)."""

    name = models.CharField(max_length=100)


class Q2Record(models.Model):
    """Q2: its post_save receiver records which thread it ran in."""

    name = models.CharField(max_length=100)


class Q3Record(models.Model):
    """Q3: its post_save receiver writes a Q3AuditLog row to the database."""

    name = models.CharField(max_length=100)


class Q3AuditLog(models.Model):
    """Q3: the row the receiver writes.

    If the caller rolls back its transaction and this row also disappears,
    the receiver's write was part of the caller's transaction.
    """

    message = models.CharField(max_length=200)
