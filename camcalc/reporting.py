"""Виведення результатів. Новий формат = новий клас Reporter (Open/Closed, Interface Segregation)."""
from __future__ import annotations

import csv
import json
from abc import ABC, abstractmethod
from dataclasses import asdict
from pathlib import Path
from typing import Sequence

from .evaluation import ScenarioResult


class Reporter(ABC):
    @abstractmethod
    def report(self, results: Sequence[ScenarioResult]) -> None: ...


class ConsoleReporter(Reporter):
    def report(self, results):
        for r in results:
            shares = ", ".join(f"≥{k}: {v} %" for k, v in r.density_share_pct.items())
            print(f"{r.scenario_key} {r.scenario_name} | {r.camera_name}, {r.h_pixels} px, h={r.camera_height} м | "
                  f"покриття {r.coverage_pct} %, з двох ракурсів {r.redundancy_pct} %, нахил {r.tilt_deg:g}°, "
                  f"мін. {r.density_min:g} px/m ({shares})")


class JsonReporter(Reporter):
    def __init__(self, path: Path):
        self.path = path

    def report(self, results):
        self.path.write_text(json.dumps([asdict(r) for r in results], ensure_ascii=False, indent=1), encoding="utf-8")
        print("JSON збережено:", self.path)


class CsvReporter(Reporter):
    """CSV з розділювачем ';' і BOM – відкривається в Excel з кирилицею."""

    def __init__(self, path: Path):
        self.path = path

    def report(self, results):
        if not results:
            return
        thresholds = list(results[0].density_share_pct)
        header = ["Код", "Варіант", "Камера", "Кількість", "Висота, м", "Роздільність, px",
                  "Покриття, %", "З двох ракурсів, %", "Нахил, °", "Мін. щільність, px/m"] + \
                 [f"Площа з ≥{t} px/m, %" for t in thresholds]
        with self.path.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(header)
            for r in results:
                w.writerow([r.scenario_key, r.scenario_name, r.camera_name, r.cameras_count, r.camera_height,
                            r.h_pixels, r.coverage_pct, r.redundancy_pct, r.tilt_deg, r.density_min] +
                           [r.density_share_pct[t] for t in thresholds])
        print("CSV збережено:", self.path)


class CompositeReporter(Reporter):
    def __init__(self, reporters: Sequence[Reporter]):
        self.reporters = list(reporters)

    def report(self, results):
        for rep in self.reporters:
            rep.report(results)
