"""종합 지표 (F5, PRD §7, D-014). 대시보드가 DB에서 읽은 엔티티로 바로 계산한다.

핵심 정의
- 무게 w(r): 필수 1.0 / 우대 0.5 / unknown 0.5 (config). 같은 공고·같은 역량이 여러 번이면 큰 무게 1번만.
- 요구 점수 score(r): r 의 역량과 대안 역량(alternatives) 중 가장 높은 판정 점수 (D-011).
- 목표 달성도 = Σ w·score / Σ w  (분석 대상 공고 전체)
- 우선순위(gain) = 그 역량을 채웠을 때 달성도가 오르는 양 = Σ_{r: skill=s} w·(1−score) / Σ w
- 공고 준비도 = 그 공고 안에서 Σ w·score / Σ w
- 분석 대상: soft 제외, skill_id 없는 요구 제외, ineligible 공고 제외(옵션)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .schemas import Category, EligibilityStatus, JobPosting, Match, Requirement, Skill, Verdict


@dataclass
class ReqScore:
    requirement: Requirement
    weight: float
    score: float
    verdict: Verdict
    via_skill_id: Optional[str]      # 점수를 준 역량 (대안일 수 있음)


@dataclass
class SkillStat:
    skill_id: str
    name: str
    category: Category
    freq: float                       # 무게 합
    posting_ids: list[str]
    required_in: list[str]
    preferred_in: list[str]
    verdict: Verdict
    score: float
    gain_pp: float                    # 채우면 오르는 달성도 (%p)
    usage_note: Optional[str] = None


@dataclass
class GoalProgress:
    pct: float                        # 0~100
    fill_met: float                   # 바에서 보라 구간 (%)
    fill_partial: float               # 바에서 앰버 구간 (%)
    share_partial: float              # 부분 충족 역량의 무게 비중 (%)
    n_met: int
    n_partial: int
    n_unmet: int


@dataclass
class Summary:
    postings: list[JobPosting]                       # 분석 대상
    excluded: list[JobPosting]                       # 자격 미달
    readiness: dict[str, Optional[float]]            # posting_id → 0~1 (요구 없으면 None)
    skills: list[SkillStat]                          # 무게 순
    priorities: list[SkillStat]                      # gain 순, 갭만
    goal: GoalProgress
    apply_now: list[tuple[JobPosting, float]]
    req_scores: list[ReqScore] = field(default_factory=list)


def weight_of(req: Requirement, cfg: dict) -> float:
    return float(cfg["scoring"]["weight"][req.priority.value])


def _verdict_score(v: Verdict, cfg: dict) -> float:
    return float(cfg["scoring"]["verdict_score"][v.value])


def score_requirement(req: Requirement, matches: dict[str, Match], cfg: dict) -> tuple[float, Verdict, Optional[str]]:
    best: tuple[float, Verdict, Optional[str]] = (0.0, Verdict.unmet, req.skill_id)
    for sid in [req.skill_id, *req.alternative_skill_ids]:
        m = matches.get(sid) if sid else None
        if m is None:
            continue
        s = _verdict_score(m.verdict, cfg)
        if s > best[0]:
            best = (s, m.verdict, sid)
    return best


def active_postings(postings: list[JobPosting], cfg: dict, include_all: bool = False) -> tuple[list[JobPosting], list[JobPosting]]:
    if include_all:
        return list(postings), []
    keep_unknown = cfg["scoring"].get("include_unknown_eligibility", True)
    ok, out = [], []
    for p in postings:
        st = p.eligibility_status
        if st == EligibilityStatus.eligible or (st == EligibilityStatus.unknown and keep_unknown):
            ok.append(p)
        else:
            out.append(p)
    return ok, out


def dedupe(requirements: list[Requirement], cfg: dict) -> list[Requirement]:
    """같은 공고 안 같은 역량은 무게가 큰 것 1개만."""
    best: dict[tuple[str, str], Requirement] = {}
    for r in requirements:
        if r.skill_id is None or r.category == Category.soft:
            continue
        k = (r.posting_id, r.skill_id)
        if k not in best or weight_of(r, cfg) > weight_of(best[k], cfg):
            best[k] = r
    return list(best.values())


def summarize(
    postings: list[JobPosting],
    requirements: list[Requirement],
    skills: list[Skill],
    matches: list[Match],
    cfg: dict,
    *,
    include_all: bool = False,
) -> Summary:
    active, excluded = active_postings(postings, cfg, include_all)
    active_ids = {p.id for p in active}
    reqs = [r for r in dedupe(requirements, cfg) if r.posting_id in active_ids]
    mby = {m.skill_id: m for m in matches}
    sby = {s.id: s for s in skills}

    scored = []
    for r in reqs:
        s, v, via = score_requirement(r, mby, cfg)
        scored.append(ReqScore(r, weight_of(r, cfg), s, v, via))
    total_w = sum(x.weight for x in scored) or 0.0

    # 공고 준비도
    readiness: dict[str, Optional[float]] = {}
    for p in active:
        mine = [x for x in scored if x.requirement.posting_id == p.id]
        w = sum(x.weight for x in mine)
        readiness[p.id] = (sum(x.weight * x.score for x in mine) / w) if w else None

    # 역량별 통계
    stats: dict[str, SkillStat] = {}
    for x in scored:
        sid = x.requirement.skill_id
        assert sid is not None
        sk = sby.get(sid)
        m = mby.get(sid)
        st = stats.get(sid)
        if st is None:
            st = stats[sid] = SkillStat(
                skill_id=sid,
                name=sk.canonical_name if sk else x.requirement.name,
                category=sk.category if sk else x.requirement.category,
                freq=0.0, posting_ids=[], required_in=[], preferred_in=[],
                verdict=m.verdict if m else Verdict.unmet,
                score=_verdict_score(m.verdict, cfg) if m else 0.0,
                gain_pp=0.0,
                usage_note=m.usage_note if m else None,
            )
        st.freq += x.weight
        st.posting_ids.append(x.requirement.posting_id)
        (st.required_in if x.requirement.priority.value == "required" else st.preferred_in).append(x.requirement.posting_id)
        if total_w:
            st.gain_pp += 100 * x.weight * (1 - x.score) / total_w
    skill_list = sorted(stats.values(), key=lambda s: (-s.freq, s.name))
    priorities = sorted([s for s in skill_list if s.gain_pp > 1e-9], key=lambda s: (-s.gain_pp, s.name))

    # 목표 달성도 (바)
    psc = float(cfg["scoring"]["verdict_score"]["partial"])
    w_met = sum(x.weight for x in scored if x.verdict == Verdict.met)
    w_partial = sum(x.weight for x in scored if x.verdict == Verdict.partial)
    fill_met = 100 * w_met / total_w if total_w else 0.0
    share_partial = 100 * w_partial / total_w if total_w else 0.0
    goal = GoalProgress(
        pct=fill_met + share_partial * psc,
        fill_met=fill_met,
        fill_partial=share_partial * psc,
        share_partial=share_partial,
        n_met=sum(1 for s in skill_list if s.verdict == Verdict.met),
        n_partial=sum(1 for s in skill_list if s.verdict == Verdict.partial),
        n_unmet=sum(1 for s in skill_list if s.verdict == Verdict.unmet),
    )

    th = float(cfg["scoring"]["apply_threshold"])
    apply_now = sorted(
        [(p, readiness[p.id]) for p in active if readiness[p.id] is not None and readiness[p.id] >= th],
        key=lambda t: -t[1],
    )
    return Summary(active, excluded, readiness, skill_list, priorities, goal, apply_now, scored)
