"""config.yaml + .env 로드. 경로는 프로젝트 루트 기준으로 풀어서 돌려준다."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def load_config(path: str | Path | None = None) -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    cfg_path = Path(path) if path else ROOT / "config.yaml"
    with open(cfg_path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def path_of(cfg: dict[str, Any], key: str) -> Path:
    """cfg['paths'][key] 를 루트 기준 절대 경로로."""
    return (ROOT / cfg["paths"][key]).resolve()


def secret(name: str) -> str:
    """.env 의 비밀값. 없으면 어떤 키를 채워야 하는지 알려 주고 멈춘다."""
    load_dotenv(ROOT / ".env")
    value = os.getenv(name, "").strip()
    if not value:
        raise ConfigError(f"{name} 이(가) .env 에 없습니다. .env.example 을 복사해 값을 채우세요.")
    return value
