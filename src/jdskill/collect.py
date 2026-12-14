"""M1 수집. 실행: 프로젝트 루트, venv, .env(ALIO_API_KEY)

    python -m jdskill.collect alio            # config alio.target_count 건
    python -m jdskill.collect alio --limit 50
    python -m jdskill.collect private         # private_jd.txt 정리 → private_jd.jsonl (회사·직무는 LLM, 본문은 원문)

원본은 data/raw/*.jsonl 에 그대로 저장 (재사용, D-008).
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from .config import ConfigError, load_config, path
from .sources.alio import AlioError, AlioSource
from .sources.manual import ManualSource


def collect_alio(limit: int) -> int:
    src = AlioSource()
    out = path("raw_alio")
    out.parent.mkdir(parents=True, exist_ok=True)
    seen, n = set(), 0
    with open(out, "w", encoding="utf-8") as f:
        for raw in src.fetch(limit):
            pid = raw.get("recrutPblntSn")
            if pid in seen:
                continue
            seen.add(pid)
            f.write(json.dumps(raw, ensure_ascii=False) + "\n")
            n += 1
            if n % 100 == 0:
                print(f"  {n}건…", flush=True)
    print(f"[alio] {n}건 저장 → {out.relative_to(out.parents[2])} (API 전체 {src.total}건)")
    return n


META_SCHEMA = {
    "type": "object",
    "properties": {"company": {"type": "string"}, "title": {"type": "string"}},
    "required": ["company", "title"],
    "additionalProperties": False,
}


def fill_meta(raws: list[dict]) -> int:
    """회사·직무가 없는 공고만 LLM으로 채운다 (본문은 건드리지 않음). 채운 개수."""
    todo = [r for r in raws if not (r.get("org") and r.get("title"))]
    if not todo:
        return 0
    from openai import OpenAI

    from .config import scrub, secret

    model = load_config()["teacher"]["model"]
    client = OpenAI(api_key=secret("OPENAI_API_KEY"))
    for r in todo:
        try:
            resp = client.chat.completions.create(
                model=model,
                temperature=0,
                response_format={"type": "json_schema", "json_schema": {"name": "meta", "schema": META_SCHEMA, "strict": True}},
                messages=[
                    {"role": "system", "content": "채용공고에서 회사명과 모집 직무명만 원문 표기 그대로 뽑는다. 모르면 빈 문자열."},
                    {"role": "user", "content": r["text"][:3000]},
                ],
            )
            j = json.loads(resp.choices[0].message.content or "{}")
        except Exception as e:  # noqa: BLE001
            print(f"  ! private_{r['idx']:03d} 메타 추출 실패: {scrub(str(e))[:120]}", file=sys.stderr)
            continue
        r.setdefault("org", j.get("company", ""))
        r["org"] = r["org"] or j.get("company", "")
        r["title"] = r.get("title") or j.get("title", "")
    return len(todo)


def same_chars(a: str, b: str) -> bool:
    """공백·줄바꿈을 뺀 글자가 같은지 (LLM이 줄바꿈만 넣었는지 검증)."""
    return re.sub(r"\s+", "", a) == re.sub(r"\s+", "", b)


def restore_breaks(raws: list[dict]) -> tuple[int, int]:
    """복붙하다 줄바꿈이 사라진 공고(400자 넘는 줄)만 LLM으로 줄바꿈을 복원한다.
    글자가 하나라도 바뀌면 버리고 원문 유지 → (복원 성공, 실패)."""
    todo = [r for r in raws if any(len(l) > 400 for l in r["text"].splitlines())]
    if not todo:
        return 0, 0
    from openai import OpenAI

    from .config import scrub, secret

    client = OpenAI(api_key=secret("OPENAI_API_KEY"))
    ok = bad = 0
    for r in todo:
        try:
            resp = client.chat.completions.create(
                model=load_config()["teacher"]["model"], temperature=0,
                messages=[
                    {"role": "system", "content": "입력 채용공고 텍스트에 줄바꿈만 넣어서 돌려준다. 섹션 제목, 항목, 문장마다 줄을 바꾼다. "
                     "글자를 추가·삭제·수정·번역하지 말고, 줄바꿈 외에는 원문을 한 글자도 바꾸지 않는다. 설명 없이 텍스트만 출력."},
                    {"role": "user", "content": r["text"]},
                ],
            )
            out = (resp.choices[0].message.content or "").strip()
        except Exception as e:  # noqa: BLE001
            print(f"  ! private_{r['idx']:03d} 줄바꿈 복원 실패: {scrub(str(e))[:120]}", file=sys.stderr)
            bad += 1
            continue
        if same_chars(out, r["text"]):
            r["text"], r["breaks_restored"] = out, True
            ok += 1
        else:
            bad += 1
            print(f"  ! private_{r['idx']:03d} LLM이 글자를 바꿔서 원문 유지", file=sys.stderr)
    return ok, bad


def check_private(use_llm: bool = True) -> int:
    src = ManualSource(path("raw_private"))
    raws = list(src.fetch(10_000))
    if not raws:
        print(f"[private] {path('raw_private').name} 가 없거나 비어 있습니다.")
        return 0
    fixed = restore_breaks(raws) if use_llm else (0, 0)
    filled = fill_meta(raws) if use_llm else 0
    posts = [src.to_posting(r) for r in raws]
    out = path("raw_private").with_suffix(".jsonl")
    with open(out, "w", encoding="utf-8") as f:
        for r in raws:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"[private] 줄바꿈 복원 {fixed[0]}개 (실패·원문 유지 {fixed[1]}) · 회사·직무 채움 {filled}개 → {out.name}")
    split = sum(1 for p in posts if p.qualification or p.preference)
    print(f"[private] {len(posts)}개 (자격/우대 구분됨 {split}개, 본문 통째 {len(posts) - split}개)")
    for p in posts:
        print(f"  - {p.posting_id} | {p.org} | {p.title} | 자격 {len(p.qualification)}자 · 우대 {len(p.preference)}자 · 본문 {len(p.body)}자")
    return len(posts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jdskill.collect")
    ap.add_argument("source", choices=["alio", "private"])
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--no-llm", action="store_true", help="private: 회사·직무 LLM 추출 안 함")
    a = ap.parse_args(argv)
    try:
        if a.source == "alio":
            collect_alio(a.limit or int(load_config()["alio"]["target_count"]))
        else:
            check_private(use_llm=not a.no_llm)
    except (AlioError, ConfigError) as e:
        print(f"[collect] 실패 → {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
