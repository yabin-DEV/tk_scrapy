from __future__ import annotations

from copy import deepcopy
from pathlib import Path
from typing import Any


DEFAULT_CONFIG: dict[str, Any] = {
    "crawler": {
        "concurrency": 2,
        "min_delay_seconds": 2.0,
        "max_delay_seconds": 6.0,
        "retries": 3,
        "navigation_timeout_ms": 45000,
        "blocked_cooldown_seconds": 180,
        "headless": True,
        "save_raw": True,
        "user_agent": None,
    },
    "regions": {
        "default": {
            "locale": "en-US",
            "timezone_id": "America/New_York",
            "accept_language": "en-US,en;q=0.9",
            "proxy": None,
        }
    },
    "classification": {
        "min_category_confidence": 0.35,
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config(path: str | Path | None) -> dict[str, Any]:
    if not path:
        return deepcopy(DEFAULT_CONFIG)

    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")

    try:
        import yaml
    except ImportError as exc:
        raise RuntimeError("PyYAML is required for YAML config files. Run: pip install PyYAML") from exc

    with config_path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle) or {}

    if not isinstance(loaded, dict):
        raise ValueError("Config file must contain a YAML object at the top level.")

    return deep_merge(DEFAULT_CONFIG, loaded)


def crawler_settings(config: dict[str, Any]) -> dict[str, Any]:
    return config.get("crawler", {})


def region_settings(config: dict[str, Any], region_key: str | None) -> dict[str, Any]:
    regions = config.get("regions", {})
    default = regions.get("default", DEFAULT_CONFIG["regions"]["default"])
    selected = regions.get(region_key or "default", default)
    return deep_merge(default, selected)
