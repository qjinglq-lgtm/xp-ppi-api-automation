from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "configs"
ENV_PATTERN = re.compile(r"^\$\{(?P<name>[A-Za-z_][A-Za-z0-9_]*)(:(?P<default>.*))?\}$")
LOCAL_ENV_FILE = PROJECT_ROOT / ".env"


def load_local_env(path: Path = LOCAL_ENV_FILE) -> None:
    if not path.exists():
        return
    with path.open("r", encoding="utf-8") as file:
        for raw_line in file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value


def load_yaml(path: Path) -> dict[str, Any]:
    load_local_env()
    with path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file) or {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML root must be a mapping: {path}")
    return _resolve_env_values(data)


def _resolve_env_values(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _resolve_env_values(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_resolve_env_values(item) for item in value]
    if isinstance(value, str):
        match = ENV_PATTERN.match(value)
        if match:
            return os.getenv(match.group("name"), match.group("default") or "")
    return value


def load_env_config(env: str) -> dict[str, Any]:
    config_path = CONFIG_DIR / f"config.{env}.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"Environment config not found: {config_path}")
    return load_yaml(config_path)


def load_users_config() -> dict[str, Any]:
    users_path = CONFIG_DIR / "users.yaml"
    if not users_path.exists():
        raise FileNotFoundError(
            f"User config not found: {users_path}. Copy users.example.yaml to users.yaml first."
        )
    return load_yaml(users_path)
