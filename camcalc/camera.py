"""Моделі камер і проєкцій. Нову проєкцію додають через реєстр, не змінюючи решту коду (Open/Closed)."""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Tuple, Type


class Projection(ABC):
    """Перетворює похилу відстань у горизонтальну щільність пікселів, px/m."""

    @abstractmethod
    def pixel_density(self, h_pixels: int, hfov_deg: float, distance: float) -> float: ...


class RectilinearProjection(Projection):
    """Звичайний (прямолінійний) об'єктив: B(d) = 2·d·tg(α/2), ρ = N/B."""

    def pixel_density(self, h_pixels, hfov_deg, distance):
        return h_pixels / (2 * distance * math.tan(math.radians(hfov_deg / 2)))


class CylindricalProjection(Projection):
    """Панорамна камера (≈180°): пікселі рівномірно за кутом, ρ = N / (α·d)."""

    def pixel_density(self, h_pixels, hfov_deg, distance):
        return h_pixels / (math.radians(hfov_deg) * distance)


PROJECTIONS: Dict[str, Type[Projection]] = {
    "rectilinear": RectilinearProjection,
    "cylindrical": CylindricalProjection,
}


@dataclass(frozen=True)
class CameraModel:
    key: str
    name: str
    hfov: float
    vfov: float
    resolutions: Tuple[int, ...]  # горизонтальні роздільності, які треба перевірити
    projection: str = "rectilinear"

    def projection_impl(self) -> Projection:
        try:
            return PROJECTIONS[self.projection]()
        except KeyError as exc:
            raise ValueError(f"Невідома проєкція {self.projection!r}; доступні: {', '.join(PROJECTIONS)}") from exc


@dataclass(frozen=True)
class Placement:
    """Розташування камери на плані: x, y (м) і напрям осі pan (°, від осі x проти год. стрілки)."""
    x: float
    y: float
    pan: float
