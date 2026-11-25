"""Геометрія приміщення: прямокутники, перешкоди."""
from __future__ import annotations

from dataclasses import dataclass
from typing import List, Tuple

Point = Tuple[float, float]


@dataclass(frozen=True)
class Rect:
    x0: float
    x1: float
    y0: float
    y1: float

    def contains(self, x: float, y: float) -> bool:
        """Точка всередині або на межі."""
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1

    def strictly_contains(self, x: float, y: float, eps: float) -> bool:
        return self.x0 + eps < x < self.x1 - eps and self.y0 + eps < y < self.y1 - eps


@dataclass(frozen=True)
class Obstacle:
    name: str
    rect: Rect
    blocks_view: bool  # False – лише виключає площу підлоги (наприклад, шафа біля стіни)


@dataclass(frozen=True)
class Room:
    width: float   # x – поперек
    length: float  # y – уздовж
    obstacles: Tuple[Obstacle, ...]

    @property
    def view_blockers(self) -> List[Obstacle]:
        return [o for o in self.obstacles if o.blocks_view]
