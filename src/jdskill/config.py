"""config.yaml + .env 로드. 비밀값은 마스킹 헬퍼로만 다룬다 (CLAUDE.md §3)."""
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
def load_config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    with open(ROOT / "config.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def path(key: str) -> Path:
    return ROOT / load_config()["paths"][key]


def secret(name: str) -> str:
    """.env 값. 값 자체는 절대 출력하지 않는다."""
    load_dotenv(ROOT / ".env")
    v = os.getenv(name, "").strip()
    if not v:
        raise ConfigError(f"{name} 이(가) .env 에 없습니다.")
    return v


def has_secret(name: str) -> bool:
    """키가 있는지만 확인 (값은 반환하지 않음). 배포판에서 OpenAI 기능 on/off 용 (D-025)."""
    load_dotenv(ROOT / ".env")
    return bool(os.getenv(name, "").strip())


def scrub(text: str, *names: str) -> str:
    """문자열에서 비밀값을 *** 로 가린다 (예외 메시지·로그용)."""
    for n in names or ("ALIO_API_KEY", "OPENAI_API_KEY", "SARAMIN_ACCESS_KEY"):
        v = os.getenv(n, "").strip()
        if v:
            text = text.replace(v, "***")
    return text
