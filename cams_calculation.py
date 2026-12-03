#!/usr/bin/env python3
"""Розрахунок покриття тестової аудиторії камерами та щільності пікселів (табл. 1.5 розділу 1).

Запуск:
    python3 cams_calculation.py                  # параметри з .env поруч зі скриптом
    python3 cams_calculation.py --env інший.env  # інший файл параметрів
    python3 cams_calculation.py --only V4,A4     # лише вибрані варіанти

Тут лише «збирання» об'єктів (composition root, Dependency Inversion): усі параметри – у .env,
логіка – в пакеті camcalc.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from camcalc.config import ConfigError, EnvSource, SettingsLoader
from camcalc.evaluation import CoverageEvaluator, TiltOptimizer
from camcalc.geometry import FloorGrid
from camcalc.reporting import CompositeReporter, ConsoleReporter, CsvReporter, JsonReporter
from camcalc.visibility import (CompositeVisibility, FullBodyVerticalRule, HorizontalFovRule,
                                MinDistanceRule, OcclusionRule)

HERE = Path(__file__).resolve().parent


def build_visibility(settings) -> CompositeVisibility:
    occ = settings.occlusion
    return CompositeVisibility([
        MinDistanceRule(settings.min_distance),
        HorizontalFovRule(),
        FullBodyVerticalRule(settings.person.feet_height, settings.person.head_height),
        OcclusionRule(settings.room.view_blockers, occ.samples, occ.t_min, occ.t_max, occ.eps),
    ])


def build_reporter(settings) -> CompositeReporter:
    reporters = [ConsoleReporter()]
    if settings.output_json:
        reporters.append(JsonReporter(HERE / settings.output_json))
    if settings.output_csv:
        reporters.append(CsvReporter(HERE / settings.output_csv))
    return CompositeReporter(reporters)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--env", default=str(HERE / ".env"), help="файл параметрів (типово .env поруч зі скриптом)")
    ap.add_argument("--only", default="", help="коди варіантів через кому, напр. V4,A4")
    args = ap.parse_args(argv)

    env_path = Path(args.env)
    if not env_path.exists() and env_path == HERE / ".env" and (HERE / ".env.example").exists():
        env_path = HERE / ".env.example"
        print("Файл .env не знайдено, використовую .env.example (створіть .env: cp .env.example .env)")
    if not env_path.exists():
        print(f"Не знайдено файл параметрів {env_path}. Скопіюйте .env.example у .env.", file=sys.stderr)
        return 2
    try:
        settings = SettingsLoader(EnvSource.from_file(env_path)).load()
    except ConfigError as exc:
        print(f"Помилка параметрів: {exc}", file=sys.stderr)
        return 2

    only = {k.strip() for k in args.only.split(",") if k.strip()}
    scenarios = [s for s in settings.scenarios if not only or s.key in only]

    points = FloorGrid(settings.grid.step, settings.grid.offset).build(settings.room)
    print(f"Розрахункових точок: {len(points)}; варіантів: {len(scenarios)}")
    evaluator = CoverageEvaluator(points, build_visibility(settings), settings.person.density_reference_height)
    optimizer = TiltOptimizer(evaluator, settings.tilt, settings.density_thresholds)

    results = [optimizer.optimize(s, n) for s in scenarios for n in s.camera.resolutions]
    build_reporter(settings).report(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
