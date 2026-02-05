from __future__ import annotations

import logging
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from spiderbox.core.exceptions import ConfigError

log = logging.getLogger(__name__)

_CONFIG_FILENAME = "spiderbox.toml"
_VALID_STEALTH = {"low", "medium", "high"}
_VALID_OUTPUT = {"json", "csv", "sqlite"}


@dataclass
class SpiderboxConfig:
    stealth: str = "medium"
    output: str = "json"
    output_dir: str = "./output"
    depth: int = 1
    verbose: bool = False
    quiet: bool = False
    db_path: str | None = None

    proxy_rotate_on_fail: bool = True
    proxy_quarantine_minutes: int = 30
    proxy_min_score: float = 0.2

    mouse_simulation: bool = True
    typing_simulation: bool = True
    canvas_noise: bool = True
    webgl_spoofing: bool = True

    requests_per_second: int = 2
    delay_between_pages_ms: int = 1000

    cache_ttl_hours: int = 24
    min_confidence: float = 0.3


def load_config(cli_overrides: dict[str, Any] | None = None) -> SpiderboxConfig:
    config = SpiderboxConfig()

    file_data = _find_config()
    if file_data:
        _apply_file(config, file_data)

    _apply_env(config)

    if cli_overrides:
        _apply_overrides(config, cli_overrides)

    _validate(config)
    return config


def _config_search_paths() -> list[Path]:
    return [
        Path.cwd() / _CONFIG_FILENAME,
        Path.home() / ".spiderbox" / _CONFIG_FILENAME,
    ]


def _find_config() -> dict[str, Any] | None:
    for path in _config_search_paths():
        if path.is_file():
            log.debug("loading config from %s", path)
            try:
                with open(path, "rb") as f:
                    return tomllib.load(f)
            except tomllib.TOMLDecodeError as exc:
                raise ConfigError(f"bad config file {path}: {exc}") from exc
    return None


def _apply_section(
    config: SpiderboxConfig,
    data: dict[str, Any],
    section: str,
    prefix: str = "",
) -> None:
    section_data = data.get(section, {})
    for key, val in section_data.items():
        attr = f"{prefix}{key}" if prefix else key
        if hasattr(config, attr):
            setattr(config, attr, val)


def _apply_file(config: SpiderboxConfig, data: dict[str, Any]) -> None:
    _apply_section(config, data, "default")
    _apply_section(config, data, "proxy", prefix="proxy_")
    _apply_section(config, data, "stealth")
    _apply_section(config, data, "rate_limit")
    _apply_section(config, data, "detection")


_ENV_MAP: dict[str, str] = {
    "SPIDERBOX_DB_PATH": "db_path",
    "SPIDERBOX_STEALTH": "stealth",
    "SPIDERBOX_OUTPUT": "output",
}


def _apply_env(config: SpiderboxConfig) -> None:
    for env_key, attr in _ENV_MAP.items():
        val = os.environ.get(env_key)
        if val:
            setattr(config, attr, val)

    if depth_str := os.environ.get("SPIDERBOX_DEPTH"):
        try:
            config.depth = int(depth_str)
        except ValueError:
            log.warning("ignoring invalid SPIDERBOX_DEPTH=%s", depth_str)

    if log_level := os.environ.get("SPIDERBOX_LOG_LEVEL"):
        config.verbose = log_level.upper() == "DEBUG"


def _apply_overrides(config: SpiderboxConfig, overrides: dict[str, Any]) -> None:
    for key, val in overrides.items():
        if val is None:
            continue
        if hasattr(config, key):
            setattr(config, key, val)


def _validate(config: SpiderboxConfig) -> None:
    if config.stealth not in _VALID_STEALTH:
        raise ConfigError(f"stealth must be one of {_VALID_STEALTH}, got '{config.stealth}'")
    if config.output not in _VALID_OUTPUT:
        raise ConfigError(f"output must be one of {_VALID_OUTPUT}, got '{config.output}'")
    if config.depth < 0:
        raise ConfigError(f"depth must be >= 0, got {config.depth}")
    if not 0 <= config.proxy_min_score <= 1:
        raise ConfigError(f"proxy min_score must be 0-1, got {config.proxy_min_score}")
    if config.cache_ttl_hours < 0:
        raise ConfigError(f"cache_ttl_hours must be >= 0, got {config.cache_ttl_hours}")
    if not 0 <= config.min_confidence <= 1:
        raise ConfigError(f"min_confidence must be 0-1, got {config.min_confidence}")
