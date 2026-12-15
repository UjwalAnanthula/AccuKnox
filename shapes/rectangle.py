"""Custom Classes in Python: the Rectangle class."""


class Rectangle:
    """A rectangle built from an integer length and width.

    Iterating over an instance yields its length first, then its width:

        >>> list(Rectangle(10, 5))
        [{'length': 10}, {'width': 5}]
    """

    def __init__(self, length: int, width: int) -> None:
        self.length = self._validate('length', length)
        self.width = self._validate('width', width)

    @staticmethod
    def _validate(name: str, value: int) -> int:
        # bool is a subclass of int, but Rectangle(True, False) is almost
        # certainly a mistake, so reject it explicitly.
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(f'{name} must be an int, got {type(value).__name__}')
        if value < 0:
            raise ValueError(f'{name} must be non-negative, got {value}')
        return value

    def __iter__(self):
        # A generator function: each for-loop over the rectangle gets a new
        # iterator, so a Rectangle can be iterated any number of times.
        yield {'length': self.length}
        yield {'width': self.width}

    def __repr__(self) -> str:
        return f'Rectangle(length={self.length}, width={self.width})'
