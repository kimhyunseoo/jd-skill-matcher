"""프로필·경험·동의어 YAML 로드와 검증 (F1)."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from .config import path_of
from .schemas import Experience, Profile


class InputError(ValueError):
    pass


def load_experiences(cfg: dict, path: str | Path | None = None) -> tuple[Profile, list[Experience]]:
    """data/experiences.yaml 을 읽는다. 없으면 example 로 대체하고 알린다."""
    p = Path(path) if path else path_of(cfg, "experiences")
    if not p.exists():
        example = path_of(cfg, "experiences_example")
        print(f"[안내] {p.name} 가 없어 샘플({example.name})을 사용합니다.", file=sys.stderr)
        p = example
    with open(p, encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    try:
        profile = Profile.model_validate(raw.get("profile") or {})
        exps = [Experience.model_validate(e) for e in raw.get("experiences") or []]
    except ValidationError as e:
        raise InputError(f"{p} 형식 오류:\n{e}") from e
    ids = [e.id for e in exps]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise InputError(f"{p}: 경험 id 중복 {sorted(dup)}")
    if not exps:
        raise InputError(f"{p}: experiences 가 비어 있습니다.")
    return profile, exps


def load_synonyms(cfg: dict) -> dict[str, list[str]]:
    p = path_of(cfg, "synonyms")
    if not p.exists():
        return {}
    with open(p, encoding="utf-8") as f:
        return {k: list(v or []) for k, v in (yaml.safe_load(f) or {}).items()}
