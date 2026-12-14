"""🔒 사용자 구역 — 매칭·판정 (F4). Skill 마다 1번 판정 (D-007).

판정 기준 (PRD F4, D-009)
- met: 프로젝트·실무에서 직접 주도적으로 사용
- partial: 보조로만 / 교육 과정에서만 → usage_note 필수 (예: "캡스톤에서 보조로만 사용 · 보완 필요")
- unmet: 관련 경험 없음
"""
from __future__ import annotations

from ..llm import LLMClient
from ..schemas import ExperienceUnit, Match, MatchEvidence, Skill


def retrieve(skill: Skill, units: list[ExperienceUnit], k: int) -> list[MatchEvidence]:
    """skill 과 가장 비슷한 경험 단위 상위 k 개.

    TODO(user): skill.embedding 과 unit.embedding 의 코사인 유사도 → 상위 k → MatchEvidence(rank 1부터)
      힌트: numpy 로 정규화한 행렬끼리 곱하면 한 번에 계산된다.
    """
    raise NotImplementedError("retrieve")


def judge(skill: Skill, candidates: list[MatchEvidence], units: dict[str, ExperienceUnit], client: LLMClient, cfg: dict) -> Match:
    """후보 근거로 met / partial / unmet 판정.

    TODO(user): 방식 선택 (선택 이유는 DECISION.md 에 기록)
      A) 유사도 임계값만으로 판정
      B) 상위 후보를 LLM에 보여주고 판정 (retrieve-then-judge)
      - 부분 충족이면 usage_note 를 채운다
      - matcher_version = cfg["versions"]["matcher"]
    """
    raise NotImplementedError("judge")


def match_skills(skills: list[Skill], units: list[ExperienceUnit], client: LLMClient, cfg: dict) -> list[Match]:
    """모든 Skill 판정. soft 카테고리는 건너뛴다 (D-016).

    TODO(user): 순서 힌트
      1. 임베딩이 없는 skill·unit 에 client.embed(...) 로 벡터 채우기
         (모델이 query/passage 구분을 지원하면 skill=query, unit=passage)
      2. skill 마다 retrieve → judge
    """
    raise NotImplementedError("match_skills")
