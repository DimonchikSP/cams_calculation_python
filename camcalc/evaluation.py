"""Оцінювання варіанта розміщення: покриття, дублювання, щільність пікселів, оптимальний нахил."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Sequence

import numpy as np

from .config import Scenario, TiltSettings
from .visibility import ViewContext, VisibilityRule


@dataclass(frozen=True)
class ScenarioResult:
    scenario_key: str
    scenario_name: str
    camera_name: str
    cameras_count: int
    camera_height: float
    h_pixels: int
    coverage_pct: float          # частка площі, яку бачить ≥1 камера
    redundancy_pct: float        # частка площі, яку бачать ≥2 камери
    tilt_deg: float
    density_min: float           # мінімальна щільність у зоні покриття, px/m
    density_share_pct: Dict[str, float]  # частка площі з щільністю ≥ порогу


class CoverageEvaluator:
    """Рахує для заданого нахилу кількість камер, що бачать точку, і максимальну щільність."""

    def __init__(self, points: np.ndarray, visibility: VisibilityRule, density_height: float):
        self.points = points
        self.visibility = visibility
        self.density_height = density_height

    def evaluate(self, scenario: Scenario, tilt: float, h_pixels: int):
        cam = scenario.camera
        proj = cam.projection_impl()
        count = np.zeros(len(self.points))
        rho = np.zeros(len(self.points))
        for pl in scenario.placements:
            for i, p in enumerate(self.points):
                d = math.hypot(p[0] - pl.x, p[1] - pl.y)
                ctx = ViewContext(cam, pl, scenario.camera_height, tilt, (p[0], p[1]), d)
                if not self.visibility.is_visible(ctx):
                    continue
                count[i] += 1
                slant = math.hypot(d, scenario.camera_height - self.density_height)
                rho[i] = max(rho[i], proj.pixel_density(h_pixels, cam.hfov, slant))
        return count, rho


class TiltOptimizer:
    """Перебирає кути нахилу й обирає найкращий за (покриття, дублювання)."""

    def __init__(self, evaluator: CoverageEvaluator, tilt: TiltSettings, thresholds: Sequence[float]):
        self.evaluator = evaluator
        self.tilts = np.arange(tilt.start, tilt.stop, tilt.step)
        self.thresholds = thresholds

    def optimize(self, scenario: Scenario, h_pixels: int) -> ScenarioResult:
        best = None
        for tilt in self.tilts:
            count, rho = self.evaluator.evaluate(scenario, float(tilt), h_pixels)
            key = ((count >= 1).mean(), (count >= 2).mean())
            if best is None or key > best[0]:
                best = (key, float(tilt), count, rho)
        (cov, red), tilt, count, rho = best
        seen = rho[count >= 1]
        return ScenarioResult(
            scenario_key=scenario.key,
            scenario_name=scenario.name,
            camera_name=scenario.camera.name,
            cameras_count=len(scenario.placements),
            camera_height=scenario.camera_height,
            h_pixels=h_pixels,
            coverage_pct=round(cov * 100, 1),
            redundancy_pct=round(red * 100, 1),
            tilt_deg=tilt,
            density_min=float(round(seen.min())) if len(seen) else 0.0,
            density_share_pct={f"{t:g}": round(float((rho >= t).mean()) * 100, 1) for t in self.thresholds},
        )
