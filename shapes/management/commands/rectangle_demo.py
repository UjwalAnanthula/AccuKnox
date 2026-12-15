"""Demonstrates iterating over a Rectangle.

Run:  python manage.py rectangle_demo
      python manage.py rectangle_demo --length 7 --width 3
"""

from django.core.management.base import BaseCommand

from shapes.rectangle import Rectangle


class Command(BaseCommand):
    help = 'Creates a Rectangle and iterates over it.'

    def add_arguments(self, parser):
        parser.add_argument('--length', type=int, default=10)
        parser.add_argument('--width', type=int, default=5)

    def handle(self, *args, **options):
        rect = Rectangle(length=options['length'], width=options['width'])
        self.stdout.write(self.style.MIGRATE_HEADING(f'Iterating over {rect!r}:'))

        for item in rect:
            self.stdout.write(f'  {item}')

        self.stdout.write(f'\nlist(rect) -> {list(rect)}')
