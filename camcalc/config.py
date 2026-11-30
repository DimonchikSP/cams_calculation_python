"""Завантаження параметрів із .env (без сторонніх бібліотек).

Порядок пріоритету: змінні оточення ОС > значення з .env.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Mapping, Optional, Tuple

from .camera import CameraModel, Placement
from .geometry import Obstacle, Rect, Room


class ConfigError(ValueError):
    """Помилка у файлі параметрів."""


def parse_env_file(path: Path) -> Dict[str, str]:
    """Читає файл KEY=VALUE; рядки з # – коментарі; лапки навколо значення знімаються."""
    values: Dict[str, str] = {}
    for n, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            raise ConfigError(f"{path.name}:{n}: очікується KEY=VALUE, отримано: {raw!r}")
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        else:
            value = value.split(" #", 1)[0].rstrip()
        values[key] = value
    return values


class EnvSource:
    """Типізований доступ до параметрів (Single Responsibility: лише читання й перетворення)."""

    def __init__(self, values: Mapping[str, str]):
        self._values = dict(values)

    @classmethod
    def from_file(cls, path: Path, use_os_environ: bool = True) -> "EnvSource":
        values = parse_env_file(path)
        if use_os_environ:
            values.update({k: v for k, v in os.environ.items() if k in values})
        return cls(values)

    def has(self, key: str) -> bool:
        return key in self._values and self._values[key] != ""

    def get_str(self, key: str, default: Optional[str] = None) -> str:
        if self.has(key):
            return self._values[key]
        if default is not None:
            return default
        raise ConfigError(f"Не задано параметр {key}")

    def get_float(self, key: str, default: Optional[float] = None) -> float:
        raw = self.get_str(key, None if default is None else repr(default))
        try:
            return float(raw)
        except ValueError as exc:
            raise ConfigError(f"{key}: очікується число, отримано {raw!r}") from exc

    def get_int(self, key: str, default: Optional[int] = None) -> int:
        return int(self.get_float(key, None if default is None else float(default)))

    def get_bool(self, key: str, default: Optional[bool] = None) -> bool:
        raw = self.get_str(key, None if default is None else str(default)).lower()
        if raw in ("1", "true", "yes", "так"):
            return True
        if raw in ("0", "false", "no", "ні"):
            return False
        raise ConfigError(f"{key}: очікується true/false, отримано {raw!r}")

    def get_list(self, key: str, sep: str = ",") -> List[str]:
        return [x.strip() for x in self.get_str(key).split(sep) if x.strip()]

    def get_floats(self, key: str, sep: str = ",") -> List[float]:
        try:
            return [float(x) for x in self.get_list(key, sep)]
        except ValueError as exc:
            raise ConfigError(f"{key}: очікується список чисел через '{sep}'") from exc


@dataclass(frozen=True)
class GridSettings:
    step: float
    offset: float


@dataclass(frozen=True)
class PersonSettings:
    feet_height: float
    head_height: float
    density_reference_height: float  # висота точки, для якої рахується щільність (тулуб)


@dataclass(frozen=True)
class TiltSettings:
    start: float
    stop: float
    step: float


@dataclass(frozen=True)
class OcclusionSettings:
    samples: int
    t_min: float
    t_max: float
    eps: float


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    camera: CameraModel
    placements: Tuple[Placement, ...]
    camera_height: float


@dataclass(frozen=True)
class Settings:
    room: Room
    grid: GridSettings
    person: PersonSettings
    tilt: TiltSettings
    occlusion: OcclusionSettings
    min_distance: float
    density_thresholds: Tuple[float, ...]
    scenarios: Tuple[Scenario, ...]
    output_json: Optional[str]
    output_csv: Optional[str]


class SettingsLoader:
    """Збирає об'єкти моделі з EnvSource."""

    def __init__(self, env: EnvSource):
        self.env = env

    def load(self) -> Settings:
        e = self.env
        room = Room(e.get_float("ROOM_WIDTH"), e.get_float("ROOM_LENGTH"), tuple(self._obstacles()))
        cameras = self._cameras()
        default_h = e.get_float("CAMERA_HEIGHT")
        return Settings(
            room=room,
            grid=GridSettings(e.get_float("GRID_STEP"), e.get_float("GRID_OFFSET")),
            person=PersonSettings(e.get_float("PERSON_FEET_HEIGHT"), e.get_float("PERSON_HEAD_HEIGHT"),
                                  e.get_float("DENSITY_REFERENCE_HEIGHT")),
            tilt=TiltSettings(e.get_float("TILT_START"), e.get_float("TILT_STOP"), e.get_float("TILT_STEP")),
            occlusion=OcclusionSettings(e.get_int("OCCLUSION_SAMPLES"), e.get_float("OCCLUSION_T_MIN"),
                                        e.get_float("OCCLUSION_T_MAX"), e.get_float("OCCLUSION_EPS")),
            min_distance=e.get_float("MIN_DISTANCE"),
            density_thresholds=tuple(e.get_floats("DENSITY_THRESHOLDS")),
            scenarios=tuple(self._scenarios(cameras, default_h)),
            output_json=e.get_str("OUTPUT_JSON", "") or None,
            output_csv=e.get_str("OUTPUT_CSV", "") or None,
        )

    def _obstacles(self):
        for key in self.env.get_list("OBSTACLES"):
            p = f"OBSTACLE_{key}_"
            coords = self.env.get_floats(p + "RECT")
            if len(coords) != 4:
                raise ConfigError(f"{p}RECT: потрібно 4 числа x0,x1,y0,y1")
            yield Obstacle(self.env.get_str(p + "NAME", key), Rect(*coords),
                           blocks_view=self.env.get_bool(p + "BLOCKS_VIEW", True))

    def _cameras(self) -> Dict[str, CameraModel]:
        cams = {}
        for key in self.env.get_list("CAMERA_MODELS"):
            p = f"CAMERA_{key}_"
            cams[key] = CameraModel(
                key=key,
                name=self.env.get_str(p + "NAME", key),
                hfov=self.env.get_float(p + "HFOV"),
                vfov=self.env.get_float(p + "VFOV"),
                resolutions=tuple(int(x) for x in self.env.get_floats(p + "RESOLUTIONS")),
                projection=self.env.get_str(p + "PROJECTION", "rectilinear"),
            )
        return cams

    def _scenarios(self, cameras: Dict[str, CameraModel], default_h: float):
        for key in self.env.get_list("SCENARIOS"):
            p = f"SCENARIO_{key}_"
            cam_key = self.env.get_str(p + "CAMERA")
            if cam_key not in cameras:
                raise ConfigError(f"{p}CAMERA: модель {cam_key!r} не описана в CAMERA_MODELS")
            yield Scenario(
                key=key,
                name=self.env.get_str(p + "NAME", key),
                camera=cameras[cam_key],
                placements=tuple(self._placements(p + "PLACEMENTS")),
                camera_height=self.env.get_float(p + "CAMERA_HEIGHT", default_h),
            )

    def _placements(self, key: str):
        for chunk in self.env.get_list(key, ";"):
            parts = [x.strip() for x in chunk.split(",")]
            if len(parts) != 3:
                raise ConfigError(f"{key}: кожна камера задається як x,y,pan; камери розділяються ';'")
            yield Placement(*(float(v) for v in parts))
