"""파이프라인 CLI (D-001 고정 파이프라인).

    python -m jdmatch.pipeline fetch --source sample
    python -m jdmatch.pipeline run --source scrape --role "AI Engineer" --limit 20
    python -m jdmatch.pipeline status

단계: fetch(수집+자격) → extract → normalize → match → recommend
사용자 구역 함수가 아직 비어 있으면(NotImplementedError) 그 단계에서 멈추고 어디를 구현해야 하는지 알려 준다.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime

from . import db, eligibility
from .config import ConfigError, load_config, path_of
from .loaders import load_experiences, load_synonyms
from .schemas import Category, FetchStatus, JobPosting, Priority, Requirement
from .sources import get_source

STEPS = ["fetch", "extract", "normalize", "match", "recommend"]


class StepNotReady(RuntimeError):
    pass


def _todo(where: str, e: NotImplementedError) -> StepNotReady:
    return StepNotReady(f"미구현: {where} — {e or 'TODO(user)'}")


def keyword_requirements(posting: JobPosting, version: str) -> list[Requirement]:
    """본문 없이 API 키워드만 있는 공고 → priority=unknown 요구 후보 (D-018). 품질 평가에서는 제외."""
    out = []
    for i, kw in enumerate(posting.keywords, 1):
        out.append(Requirement(
            id=f"{posting.id}#k{i}", posting_id=posting.id, name=kw, category=Category.etc,
            priority=Priority.unknown, source_span=kw, extractor_version=f"{version}+keywords",
        ))
    return out


def _client(cfg):
    from .llm import LLMClient

    return LLMClient(cfg)  # 백엔드는 config llm.backend 또는 JDM_LLM_BACKEND


# ---------- 단계 ----------
def step_fetch(cfg, conn, args) -> None:
    profile, _ = load_experiences(cfg)
    role = args.role or profile.target_role
    src = get_source(cfg, args.source)
    if args.urls and src.name == "scrape":
        postings = src.from_urls(args.urls)  # type: ignore[attr-defined]
    else:
        postings = src.fetch(role, args.limit)
    postings = eligibility.apply(profile, postings)
    db.save(conn, "postings", postings, replace_all=not args.append)
    db.set_meta(conn, "role", role)
    db.set_meta(conn, "fetched_at", datetime.now().isoformat(timespec="seconds"))
    by = {}
    for p in postings:
        by[p.fetch_status.value] = by.get(p.fetch_status.value, 0) + 1
    print(f"[fetch] {src.name}: {len(postings)}건 {by}")


def step_extract(cfg, conn, args) -> None:
    try:
        from .extract.extractor import extract_posting
    except ImportError as e:  # pragma: no cover
        raise StepNotReady(str(e)) from e
    profile, _ = load_experiences(cfg)
    client = _client(cfg)
    version = cfg["versions"]["extractor"]
    postings = db.load(conn, "postings")
    reqs: list[Requirement] = []
    updated = []
    for p in postings:
        if p.fetch_status == FetchStatus.metadata_only:
            reqs += keyword_requirements(p, version)
            updated.append(p)
            continue
        if p.fetch_status != FetchStatus.ok:
            updated.append(p)
            continue
        try:
            res = extract_posting(p, client, cfg)
        except NotImplementedError as e:
            raise _todo("src/jdmatch/extract/extractor.py: extract_posting", e) from e
        reqs += res.requirements
        if res.eligibility is not None and p.source != "saramin":
            # API 구조화 값이 없을 때만 LLM이 뽑은 자격을 쓴다
            p = p.model_copy(update={"eligibility": res.eligibility})
        updated.append(p)
    db.save(conn, "postings", eligibility.apply(profile, updated), replace_all=True)
    db.save(conn, "requirements", reqs, replace_all=True)
    print(f"[extract] 요구 역량 {len(reqs)}개 · LLM 호출 {client.calls}")


def step_normalize(cfg, conn, args) -> None:
    from .normalize.normalizer import normalize

    reqs = db.load(conn, "requirements")
    try:
        skills, reqs = normalize(reqs, _client(cfg), cfg, load_synonyms(cfg))
    except NotImplementedError as e:
        raise _todo("src/jdmatch/normalize/normalizer.py: normalize", e) from e
    db.save(conn, "skills", skills, replace_all=True)
    db.save(conn, "requirements", reqs, replace_all=True)
    print(f"[normalize] 역량 {len(skills)}개로 정규화")


def step_match(cfg, conn, args) -> None:
    from .match.matcher import match_skills
    from .match.units import build_units

    _, exps = load_experiences(cfg)
    client = _client(cfg)
    try:
        units = build_units(exps)
        matches = match_skills(db.load(conn, "skills"), units, client, cfg)
    except NotImplementedError as e:
        raise _todo("src/jdmatch/match/ (units.build_units / matcher.match_skills)", e) from e
    db.save(conn, "experiences", exps, replace_all=True)
    db.save(conn, "units", units, replace_all=True)
    db.save(conn, "matches", matches, replace_all=True)
    by = {}
    for m in matches:
        by[m.verdict.value] = by.get(m.verdict.value, 0) + 1
    print(f"[match] {by}")


def step_recommend(cfg, conn, args) -> None:
    from .aggregate import summarize
    from .recommend.recommender import recommend

    _, exps = load_experiences(cfg)
    summary = summarize(db.load(conn, "postings"), db.load(conn, "requirements"),
                        db.load(conn, "skills"), db.load(conn, "matches"), cfg)
    try:
        recs = recommend(summary, exps, _client(cfg), cfg)
    except NotImplementedError as e:
        raise _todo("src/jdmatch/recommend/recommender.py (AI 담당, 일요일)", e) from e
    db.save(conn, "recommendations", recs, replace_all=True)
    print(f"[recommend] 추천 {len(recs)}개")


RUNNERS = {
    "fetch": step_fetch, "extract": step_extract, "normalize": step_normalize,
    "match": step_match, "recommend": step_recommend,
}


def cmd_status(cfg, conn) -> None:
    print(f"DB: {path_of(cfg, 'db')}")
    for k in ("role", "fetched_at"):
        print(f"  {k}: {db.get_meta(conn, k)}")
    for t in db.TABLES:
        n = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  {t:16s} {n}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jdmatch.pipeline", description="JD 역량 매칭 파이프라인")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ["run", *STEPS]:
        sp = sub.add_parser(name)
        sp.add_argument("--source", choices=["local", "sample", "saramin", "scrape"], default=None)
        sp.add_argument("--role", default=None, help="목표 직무 (기본: 프로필 target_role)")
        sp.add_argument("--limit", type=int, default=20)
        sp.add_argument("--urls", nargs="*", help="scrape 소스에서 API 없이 가져올 공고 URL")
        sp.add_argument("--append", action="store_true", help="fetch 결과를 기존 공고에 추가")
        if name == "run":
            sp.add_argument("--until", choices=STEPS, default="recommend")
    sub.add_parser("status")
    args = ap.parse_args(argv)

    cfg = load_config()
    conn = db.connect(path_of(cfg, "db"))
    if args.cmd == "status":
        cmd_status(cfg, conn)
        return 0
    steps = STEPS[: STEPS.index(args.until) + 1] if args.cmd == "run" else [args.cmd]
    for s in steps:
        try:
            RUNNERS[s](cfg, conn, args)
        except StepNotReady as e:
            print(f"[{s}] 멈춤 → {e}", file=sys.stderr)
            return 2
        except ConfigError as e:
            print(f"[{s}] 설정 필요 → {e}", file=sys.stderr)
            return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
