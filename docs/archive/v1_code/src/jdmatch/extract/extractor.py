"""🔒 사용자 구역 — 요구 역량 추출 (F2).

파이프라인은 extract_posting() 하나만 부른다 (pipeline.step_extract).
AI는 시그니처와 TODO만 작성했다. 구현 후 리뷰를 요청하면 된다.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..llm import LLMClient
from ..schemas import Eligibility, JobPosting, Requirement
from .output_schema import ExtractionOutput

PROMPT_DIR = Path(__file__).parent / "prompts"


@dataclass
class ExtractionResult:
    requirements: list[Requirement]
    eligibility: Optional[Eligibility]   # 공고에서 읽은 자격. 못 읽으면 None
    unmatched_spans: list[str]           # 원문에 없는 source_span 을 가진 requirement id (환각 의심)


def load_prompt(version: str) -> str:
    """prompts/{version}.md 를 읽는다. 예: load_prompt("ext-v1")"""
    return (PROMPT_DIR / f"{version}.md").read_text(encoding="utf-8")


def build_messages(posting: JobPosting, cfg: dict) -> list[dict[str, str]]:
    """LLM에 보낼 messages 를 만든다.

    TODO(user):
      - system: load_prompt(cfg["versions"]["extractor"])
      - user: 공고 본문 (posting.raw_text). 제목·회사도 넣을지 결정
    """
    raise NotImplementedError("build_messages")


def to_requirements(output: ExtractionOutput, posting: JobPosting, version: str) -> list[Requirement]:
    """LLM 출력(ExtractionOutput) → 도메인 엔티티 Requirement 목록.

    TODO(user):
      - id 는 f"{posting.id}#r{n}" (n 은 1부터)
      - extractor_version = version
      - skill_id 는 아직 None (정규화 단계에서 채움)
    """
    raise NotImplementedError("to_requirements")


def check_source_spans(requirements: list[Requirement], raw_text: str) -> list[str]:
    """source_span 이 원문에 실제로 있는지 검사해, 없는 requirement 의 id 목록을 돌려준다.

    TODO(user):
      - 공백·줄바꿈 차이로 오탐이 나지 않게 비교 전에 정규화할 것
      - PRD 성공 기준: 원문 포함률 ≥ 95%
    """
    raise NotImplementedError("check_source_spans")


def extract_posting(posting: JobPosting, client: LLMClient, cfg: dict) -> ExtractionResult:
    """공고 1개 → 요구 역량 + 지원 자격.

    TODO(user): 순서 힌트
      1. messages = build_messages(...)
      2. raw = client.chat_json(messages, json_schema=ExtractionOutput.model_json_schema())
      3. output = ExtractionOutput.model_validate(raw)  — 실패하면 1회 재시도 (PRD §8 신뢰성)
      4. requirements = to_requirements(...), eligibility 변환
      5. unmatched = check_source_spans(...)
    """
    raise NotImplementedError("extract_posting")
