from django.test import SimpleTestCase

from .rectangle import Rectangle


class RectangleTests(SimpleTestCase):
    def test_init_requires_length_and_width(self):
        with self.assertRaises(TypeError):
            Rectangle()  # type: ignore[call-arg]
        with self.assertRaises(TypeError):
            Rectangle(10)  # type: ignore[call-arg]

    def test_stores_length_and_width(self):
        rect = Rectangle(length=10, width=5)
        self.assertEqual((rect.length, rect.width), (10, 5))

    def test_iterates_length_then_width(self):
        self.assertEqual(list(Rectangle(10, 5)), [{'length': 10}, {'width': 5}])

    def test_for_loop_order(self):
        items = []
        for item in Rectangle(3, 4):
            items.append(item)
        self.assertEqual(items, [{'length': 3}, {'width': 4}])

    def test_can_be_iterated_more_than_once(self):
        rect = Rectangle(2, 1)
        self.assertEqual(list(rect), list(rect))

    def test_rejects_non_int(self):
        for bad in (1.5, '10', None, True):
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                Rectangle(bad, 5)
            with self.subTest(bad=bad), self.assertRaises(TypeError):
                Rectangle(5, bad)

    def test_rejects_negative(self):
        with self.assertRaises(ValueError):
            Rectangle(-1, 5)
        with self.assertRaises(ValueError):
            Rectangle(5, -1)
