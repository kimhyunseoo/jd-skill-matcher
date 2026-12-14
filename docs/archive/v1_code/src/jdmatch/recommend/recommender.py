"""🤖 AI 구역 — 보완 프로젝트 추천 (F8, D-012, D-015). 일요일 구현 예정."""
from __future__ import annotations

from ..aggregate import Summary
from ..llm import LLMClient
from ..schemas import Experience, ProjectRecommendation


def recommend(summary: Summary, experiences: list[Experience], client: LLMClient, cfg: dict) -> list[ProjectRecommendation]:
    # TODO(ai): 우선순위 상위 갭(priority_top_n) + 경험 요약 → LLM structured output 1회 → 갭 목록 밖 역량 검사
    raise NotImplementedError("recommend (AI 담당, 일요일)")
