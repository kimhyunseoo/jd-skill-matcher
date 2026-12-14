"""🔒 사용자 구역 — 경험을 검색 단위(ExperienceUnit)로 쪼갠다 (F4, PRD §6)."""
from __future__ import annotations

from ..schemas import Experience, ExperienceUnit


def build_units(experiences: list[Experience]) -> list[ExperienceUnit]:
    """경험 → 검색 단위 문장들.

    TODO(user): 생각할 것
      - 무엇을 한 단위로 볼지: tech_stack 항목, role, achievements 각 문장, 요약(summary)
      - 기술 이름 하나("Docker")만 있는 단위는 맥락이 없다 → 제목·역할을 붙일지
      - id 는 f"{experience_id}#u{n}"
      - 임베딩은 여기서 하지 않고 matcher 에서 (여기는 순수 함수로 두면 테스트가 쉽다)
    """
    raise NotImplementedError("build_units")
