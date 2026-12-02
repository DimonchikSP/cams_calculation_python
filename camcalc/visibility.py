"""Правила видимості людини камерою. Кожне правило – окремий клас (Single Responsibility),
набір правил комбінується в CompositeVisibility (Open/Closed, Liskov)."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Sequence

import numpy as np

from .camera import CameraModel, Placement
from .geometry import Obstacle, Point


@dataclass(frozen=True)
class ViewContext:
    camera: CameraModel
    placement: Placement
    camera_height: float
    tilt: float          # кут нахилу осі камери вниз від горизонту, °
    point: Point
    distance: float      # горизонтальна відстань камера–точка, м


class VisibilityRule(ABC):
    @abstractmethod
    def is_visible(self, ctx: ViewContext) -> bool: ...


class MinDistanceRule(VisibilityRule):
    def __init__(self, min_distance: float):
        self.min_distance = min_distance

    def is_visible(self, ctx):
        return ctx.distance >= self.min_distance


class HorizontalFovRule(VisibilityRule):
    def is_visible(self, ctx):
        dx, dy = ctx.point[0] - ctx.placement.x, ctx.point[1] - ctx.placement.y
        ang = math.degrees(math.atan2(dy, dx)) - ctx.placement.pan
        ang = (ang + 180) % 360 - 180
        return abs(ang) <= ctx.camera.hfov / 2


class FullBodyVerticalRule(VisibilityRule):
    """Ноги й голова людини мають потрапити у вертикальний кут огляду."""

    def __init__(self, feet_height: float, head_height: float):
        self.feet = feet_height
        self.head = head_height

    def is_visible(self, ctx):
        h, d, half = ctx.camera_height, ctx.distance, ctx.camera.vfov / 2
        a_feet = math.degrees(math.atan2(h - self.feet, d))
        a_head = math.degrees(math.atan2(h - self.head, d))
        return ctx.tilt - half <= a_head and a_feet <= ctx.tilt + half


class OcclusionRule(VisibilityRule):
    """Промінь камера→точка не має проходити крізь перешкоди (перевірка дискретизацією відрізка)."""

    def __init__(self, obstacles: Sequence[Obstacle], samples: int, t_min: float, t_max: float, eps: float):
        self.obstacles = list(obstacles)
        self.ts = np.linspace(t_min, t_max, samples)
        self.eps = eps

    def is_visible(self, ctx):
        px, py = ctx.placement.x, ctx.placement.y
        qx, qy = ctx.point
        for o in self.obstacles:
            for t in self.ts:
                if o.rect.strictly_contains(px + (qx - px) * t, py + (qy - py) * t, self.eps):
                    return False
        return True


class CompositeVisibility(VisibilityRule):
    """Точка видима, якщо виконано всі правила (дешеві правила ставити першими)."""

    def __init__(self, rules: Sequence[VisibilityRule]):
        self.rules = list(rules)

    def is_visible(self, ctx):
        return all(rule.is_visible(ctx) for rule in self.rules)
