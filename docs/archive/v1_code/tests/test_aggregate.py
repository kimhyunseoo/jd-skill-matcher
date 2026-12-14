from datetime import date

import pytest

from jdmatch.aggregate import summarize
from jdmatch.schemas import (Category as C, EligibilityStatus as E, JobPosting, Match, Priority as P,
                             Requirement, Skill, Verdict as V)


def post(pid, st=E.eligible):
    return JobPosting(id=pid, company="A", title="t", source="sample", collected_at=date(2026, 12, 11), eligibility_status=st)


def req(rid, pid, sid, pr=P.required, cat=C.framework, alts=()):
    return Requirement(id=rid, posting_id=pid, name=sid, category=cat, priority=pr, skill_id=sid,
                       alternative_skill_ids=list(alts), extractor_version="t")


def m(sid, v):
    return Match(skill_id=sid, verdict=v, score={"met": 1, "partial": .3, "unmet": 0}[v.value], matcher_version="t")


def skills(*ids):
    return [Skill(id=i, canonical_name=i, category=C.framework) for i in ids]


def test_prd_example_priorities(cfg):
    # PRD §7 예시: Docker 6개 필수 미충족, RAG 4개 부분, K8s 우대 2개 미충족, 나머지 충족으로 무게 합 20
    posts = [post(f"p{i}") for i in range(8)]
    reqs = [req(f"d{i}", f"p{i}", "docker") for i in range(6)]
    reqs += [req(f"r{i}", f"p{i}", "rag") for i in range(4)]
    reqs += [req(f"k{i}", f"p{i}", "k8s", pr=P.preferred) for i in range(2)]
    reqs += [req(f"y{i}", f"p{i}", "python") for i in range(8)]       # 8 → 합 6+4+1+8 = 19
    reqs += [req("x0", "p0", "git")]                                   # +1 → 20
    ms = [m("docker", V.unmet), m("rag", V.partial), m("k8s", V.unmet), m("python", V.met), m("git", V.met)]
    s = summarize(posts, reqs, skills("docker", "rag", "k8s", "python", "git"), ms, cfg)
    gains = {x.skill_id: round(x.gain_pp, 6) for x in s.priorities}
    assert gains == {"docker": 30.0, "rag": 14.0, "k8s": 5.0}
    assert [x.skill_id for x in s.priorities] == ["docker", "rag", "k8s"]
    # 달성도 = (9 + 4*0.3) / 20
    assert s.goal.pct == pytest.approx(51.0)
    assert s.goal.fill_met == pytest.approx(45.0)
    assert s.goal.fill_partial == pytest.approx(6.0)
    # 우선순위 gain 합 + 달성도 = 100
    assert sum(x.gain_pp for x in s.priorities) + s.goal.pct == pytest.approx(100.0)


def test_ineligible_excluded_and_soft_ignored(cfg):
    posts = [post("a"), post("b", E.ineligible)]
    reqs = [req("a1", "a", "py"), req("b1", "b", "go"), req("a2", "a", "comm", cat=C.soft)]
    s = summarize(posts, reqs, skills("py", "go", "comm"), [m("py", V.met)], cfg)
    assert [p.id for p in s.postings] == ["a"] and [p.id for p in s.excluded] == ["b"]
    assert [x.skill_id for x in s.skills] == ["py"]
    assert s.goal.pct == pytest.approx(100.0)
    assert [p.id for p, _ in s.apply_now] == ["a"]


def test_alternative_satisfies(cfg):
    posts = [post("a")]
    reqs = [req("a1", "a", "pytorch", alts=["tensorflow"])]
    s = summarize(posts, reqs, skills("pytorch", "tensorflow"), [m("pytorch", V.unmet), m("tensorflow", V.met)], cfg)
    assert s.readiness["a"] == pytest.approx(1.0)
    assert s.priorities == []


def test_duplicate_in_same_posting_counts_once_with_max_weight(cfg):
    posts = [post("a")]
    reqs = [req("a1", "a", "py", pr=P.preferred), req("a2", "a", "py", pr=P.required)]
    s = summarize(posts, reqs, skills("py"), [], cfg)
    assert s.skills[0].freq == 1.0 and s.skills[0].required_in == ["a"]


def test_readiness_threshold(cfg):
    posts = [post("a"), post("b")]
    reqs = [req("a1", "a", "py"), req("a2", "a", "go"), req("b1", "b", "py")]
    s = summarize(posts, reqs, skills("py", "go"), [m("py", V.met)], cfg)
    assert s.readiness == {"a": 0.5, "b": 1.0}
    assert [p.id for p, _ in s.apply_now] == ["b"]   # 기준 0.6
