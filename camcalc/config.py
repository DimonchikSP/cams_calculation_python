"""Завантаження параметрів із .env (без сторонніх бібліотек).

Порядок пріоритету: змінні оточення ОС > значення з .env.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Mapping, Optional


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
