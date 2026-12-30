from dataclasses import dataclass
from enum import Enum

LIMIT = 10


class Mode(Enum):
    EASY = 1
    HARD = 3

    def times(self, n: int) -> int:
        return self.value * n


@dataclass
class Point:
    x: float
    y: float = 2.0
    tags: list[str] = []

    def __add__(self, o: "Point") -> "Point":
        return Point(self.x + o.x, self.y + o.y)

    def length(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5


def double(n: int):
    return n * 2
