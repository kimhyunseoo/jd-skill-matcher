"""🔒 사용자 구역 — 정규화 (F3): 공고마다 다른 표현을 하나의 Skill 로 묶는다.

파이프라인은 normalize() 하나만 부른다 (pipeline.step_normalize).
"""
from __future__ import annotations

from ..llm import LLMClient
from ..schemas import Requirement, Skill


def normalize(
    requirements: list[Requirement],
    client: LLMClient,
    cfg: dict,
    synonyms: dict[str, list[str]],
) -> tuple[list[Skill], list[Requirement]]:
    """요구 역량 → (정규화된 Skill 목록, skill_id·alternative_skill_ids 를 채운 Requirement 목록).

    TODO(user): 생각할 것
      - 동의어 사전(synonyms: 대표 표기 → 다른 표기들)을 먼저 적용할지, 임베딩 뒤 보정으로 쓸지
      - 임베딩: client.embed(texts) → 코사인 유사도 → 임계값 이상이면 같은 Skill
        (임계값은 config.yaml 에 두고 평가로 조정, CLAUDE.md §5)
      - 묶음의 대표 이름(canonical_name)을 무엇으로 정할지 (가장 많이 나온 표기? 사전의 대표?)
      - category 가 다르면 묶지 않을지
      - alternatives 도 같은 방식으로 Skill 에 연결 → alternative_skill_ids
      - Skill.id 는 사람이 읽을 수 있는 slug 권장 (예: "vector-database")
    """
    raise NotImplementedError("normalize")
