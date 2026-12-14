"""지원 자격 판정 (F5, D-008). LLM 없이 규칙으로."""
from __future__ import annotations

from .schemas import DEGREE_RANK, Eligibility, EligibilityStatus, JobPosting, Profile


def judge(profile: Profile, elig: Eligibility) -> EligibilityStatus:
    """
    - 요구 연차 > 내 연차, 또는 요구 학력 > 내 학력 → ineligible
    - 요구 연차를 모르면 → unknown (확인 필요, 분석에는 포함)
    - 그 외 → eligible
    """
    if elig.min_years is not None and elig.min_years > profile.years:
        return EligibilityStatus.ineligible
    if elig.degree is not None and DEGREE_RANK[elig.degree] > DEGREE_RANK[profile.degree]:
        return EligibilityStatus.ineligible
    if elig.min_years is None:
        return EligibilityStatus.unknown
    return EligibilityStatus.eligible


def apply(profile: Profile, postings: list[JobPosting]) -> list[JobPosting]:
    return [p.model_copy(update={"eligibility_status": judge(profile, p.eligibility)}) for p in postings]
