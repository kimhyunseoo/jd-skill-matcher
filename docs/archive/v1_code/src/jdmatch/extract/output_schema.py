"""🔒 사용자 구역 — LLM 출력 스키마 (F2, Context Engineering).

LLM이 돌려줄 JSON의 모양을 Pydantic으로 정의한다.
`ExtractionOutput.model_json_schema()` 를 LLMClient.chat(json_schema=...) 에 넘기면 출력이 이 모양으로 제한된다.

설계할 때 볼 것
- PRD §6 Requirement: name(영어), category, priority, source_span, alternatives
- PRD F2: 지원 자격(연차·학력)은 요구 역량이 아니라 공고 단위로 따로 (D-008)
- D-010 역량 표기는 영어, 원문은 source_span 에 한국어 그대로
- D-011 "A 또는 B" 는 한 항목 + alternatives
- D-016 소프트 스킬은 category=soft 로 추출만

TODO(user): 아래 두 모델의 필드를 설계한다.
  힌트: Field(description=...) 에 적은 설명도 스키마에 들어가 모델에게 전달된다 → 프롬프트의 일부처럼 쓸 수 있다.
  힌트: enum 은 schemas.py 의 Category / Priority / Degree 를 재사용할 수 있다.
"""
from __future__ import annotations

from pydantic import BaseModel


class ExtractedRequirement(BaseModel):
    """공고 속 요구 역량 1개 (LLM 출력 단위)."""
    # TODO(user)


class ExtractedEligibility(BaseModel):
    """공고의 지원 자격 (연차·학력)."""
    # TODO(user)


class ExtractionOutput(BaseModel):
    """공고 1개에 대한 LLM 출력 전체."""
    # TODO(user)
