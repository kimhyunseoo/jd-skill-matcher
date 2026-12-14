"""PRD §6 도메인 엔티티. 파이프라인 전체가 이 모델만 주고받는다 (CLAUDE.md §5).

LLM이 내놓는 원시 출력 스키마는 여기가 아니라 extract/output_schema.py (사용자 구역).
"""
from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ---------- 열거형 ----------
class Category(str, Enum):
    language = "language"
    framework = "framework"
    ml_dl = "ml_dl"
    data = "data"
    infra_mlops = "infra_mlops"
    experience_type = "experience_type"
    domain = "domain"
    soft = "soft"          # 추출만, 매칭·지표·추천 제외 (D-016)
    etc = "etc"


class Priority(str, Enum):
    required = "required"
    preferred = "preferred"
    unknown = "unknown"    # API 키워드만 있는 공고 (D-018)


class Degree(str, Enum):
    none = "none"
    bachelor = "bachelor"
    master = "master"
    phd = "phd"


DEGREE_RANK = {Degree.none: 0, Degree.bachelor: 1, Degree.master: 2, Degree.phd: 3}


class EligibilityStatus(str, Enum):
    eligible = "eligible"
    ineligible = "ineligible"
    unknown = "unknown"


class Verdict(str, Enum):
    met = "met"
    partial = "partial"
    unmet = "unmet"


class ExperienceType(str, Enum):
    project = "project"
    education = "education"
    certification = "certification"
    work = "work"
    etc = "etc"


class UnitKind(str, Enum):
    tech = "tech"
    role = "role"
    achievement = "achievement"
    summary = "summary"


class FetchStatus(str, Enum):
    ok = "ok"
    metadata_only = "metadata_only"            # 본문 없음 (API만)
    skipped_image_only = "skipped_image_only"  # 본문이 이미지뿐 (D-019)
    failed = "failed"


# ---------- 프로필·경험 ----------
class Profile(BaseModel):
    target_role: str
    degree: Degree
    years: int = Field(ge=0)


class Experience(BaseModel):
    id: str
    title: str
    type: ExperienceType
    period: str
    tech_stack: list[str] = []
    role: str = ""
    achievements: list[str] = []
    description: Optional[str] = None


class ExperienceUnit(BaseModel):
    id: str                      # "{experience_id}#u{n}"
    experience_id: str
    kind: UnitKind
    text: str
    embedding: Optional[list[float]] = Field(default=None, repr=False)


# ---------- 공고 ----------
class Eligibility(BaseModel):
    min_years: Optional[int] = None    # 신입 가능이면 0, 모르면 None
    degree: Optional[Degree] = None    # 모르면 None
    source_span: Optional[str] = None  # 근거 문구 (추출 시)


class JobPosting(BaseModel):
    id: str
    company: str
    title: str
    raw_text: str = ""                 # 본문. API만 있으면 빈 문자열
    source: str                        # local | saramin | scrape | sample
    url: str = ""
    collected_at: date
    keywords: list[str] = []           # API 키워드 (본문 없을 때 후보)
    eligibility: Eligibility = Eligibility()
    eligibility_status: EligibilityStatus = EligibilityStatus.unknown
    fetch_status: FetchStatus = FetchStatus.ok
    source_note: Optional[str] = None


# ---------- 요구 역량 ----------
class Requirement(BaseModel):
    id: str                            # "{posting_id}#r{n}"
    posting_id: str
    name: str                          # 영어 표기 (D-010)
    category: Category
    priority: Priority
    source_span: str = ""              # 공고 원문 인용
    alternatives: list[str] = []       # "A 또는 B" (D-011)
    skill_id: Optional[str] = None     # 정규화 후
    alternative_skill_ids: list[str] = []  # alternatives 정규화 결과
    extractor_version: str


class Skill(BaseModel):
    id: str
    canonical_name: str
    category: Category
    aliases: list[str] = []
    embedding: Optional[list[float]] = Field(default=None, repr=False)


# ---------- 매칭 ----------
class MatchEvidence(BaseModel):
    skill_id: str
    unit_id: str
    similarity: float
    rank: int


class Match(BaseModel):
    skill_id: str
    verdict: Verdict
    score: float = Field(ge=0, le=1)
    rationale: str = ""
    usage_note: Optional[str] = None   # 부분 충족 메모 (D-009)
    matcher_version: str
    evidence: list[MatchEvidence] = []


# ---------- 추천 ----------
class ProjectRecommendation(BaseModel):
    id: str
    title: str
    summary: str
    target_skill_ids: list[str]
    builds_on: Optional[str] = None
    steps: list[str]
    duration_weeks: int
    deliverable: str
    related_posting_ids: list[str] = []
    recommender_version: str
    human_rating: Optional[int] = Field(default=None, ge=1, le=5)


# ---------- 평가 ----------
class EvalRun(BaseModel):
    run_id: str
    target: str                        # extraction | matching | recommendation
    created_at: datetime
    config: dict
    metrics: dict
    note: str = ""
