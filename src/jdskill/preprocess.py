"""M2 전처리 (D-005, D-010). 실행: 프로젝트 루트, venv

    python -m jdskill.preprocess

입력  data/raw/alio_it.jsonl, data/raw/private_jd.jsonl(없으면 private_jd.txt)
출력  data/processed/postings.jsonl   공고 1개 = 1줄 (excluded_reason 포함)
      data/processed/sentences.jsonl  문장 1개 = 1줄 (tag, split, dup_of, leak)
      data/labeled/splits.json        공고 ID 단위 train/val/test
      reports/preprocess.json         단계별 수치

[개념] 데이터 누수 (D-010)
  공공 공고는 같은 문장이 수십~수백 공고에 반복된다. 문장 단위로 train/test 를 나누면 시험 문장을
  학습 때 이미 본 셈이라 F1이 부풀려진다. 그래서 ① 공고 단위로 나누고 ② test 공고 문장과 글자가
  같은 문장은 train 에서 뺀다(leak=True). 분할은 posting_id 해시로 정해서, 공고가 추가돼도 기존 공고의
  소속이 바뀌지 않는다.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .config import load_config, path
from .sources.alio import AlioSource
from .sources.base import JobPosting
from .sources.manual import ManualSource

# ---------- 규칙 ----------
BULLET = re.compile(r"^(?:[\s□■○●◦·•\-–\*※ㅇ▶▷◆◇>]|\(?\d{1,2}[.)]|\(?[가-하][.)]|[①-⑳]|\(\d{1,2}\))+\s*")

# 역량이 아닌 공통 문구 (줄 단위 제거). key = 제거 사유 (리포트용)
NOISE: dict[str, re.Pattern] = {
    "military": re.compile(r"병역|군필|전역|군복무|병역특례"),
    "disqualify": re.compile(r"결격|피성년후견|파산|금고\s*이상|국가공무원법|인사규정\s*[\d.]*\s*\(?채용결격"),
    "no_limit": re.compile(r"(연령|성별|학력|외국어|전공|경력)[^\n]{0,20}제한\s*(없|무)"),
    "age": re.compile(r"(만\s*\d+\s*세|청년고용촉진|\d+세\s*~\s*\d+세|정년|출생자)"),
    "availability": re.compile(r"(전일\s*근무|즉시\s*근무|근무\s*가능한\s*자|임용예정일|채용예정일|입사예정일).*(가능|이전|기준)"),
    "residence": re.compile(r"주민등록상|주소지|거주자"),
    "refer": re.compile(r"^(?:.{0,20})(공고문|붙임|첨부파일?|별첨)\s*(참조|참고)"),
    "location": re.compile(r"^근무\s*지\s*[:：]"),
}
HEADER = re.compile(r"^[\[<【(]?\s*(공통|기타|공통\s*사항|공통\s*자격|공통\s*지원\s*자격|직종별.*|분야별.*|응시\s*자격|지원\s*자격|자격\s*요건|우대\s*사항|일반)\s*[\]>】)]?\s*[:：]?$")
SOCIAL = re.compile(r"취업지원대상|국가유공|보훈|장애인|저소득|기초생활|차상위|북한이탈|다문화|한부모|의사자|의상자|경력\s*단절|경력보유여성|이전지역\s*인재|지역\s*인재|산재|고졸\s*인재|사회형평")
SENT_END = re.compile(r"(?<=[다음함됨임])\.\s+(?=\S)")
ATTACH_ONLY = re.compile(r"첨부|붙임|공고문\s*참조")


@dataclass
class Sentence:
    sent_id: str
    posting_id: str
    sector: str
    field: str        # qual | pref | body
    text: str
    tag: str = "normal"          # normal | social_pref
    split: str = ""
    dup_of: str | None = None    # 같은 글자 문장의 첫 sent_id
    leak: bool = False           # train/val 인데 test 문장과 같은 글자


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def split_lines(text: str) -> list[str]:
    out = []
    for ln in text.replace("\r\n", "\n").split("\n"):
        ln = BULLET.sub("", norm(ln))
        for part in SENT_END.split(ln):
            part = norm(part)
            if part:
                out.append(part)
    return out


def classify(line: str) -> str | None:
    """제거 사유 (없으면 None = 남김)."""
    if len(line) < 5 or not re.search(r"[가-힣A-Za-z]{2}", line):
        return "too_short"
    if HEADER.match(line):
        return "header"
    for k, rx in NOISE.items():
        if rx.search(line):
            return k
    return None


def split_of(posting_id: str, sector: str, cfg: dict) -> str:
    """posting_id 해시로 고정 분할. 사기업은 test 비율을 높게 (D-012)."""
    h = int(hashlib.md5(posting_id.encode()).hexdigest(), 16) % 100
    test = cfg["test_pct_private"] if sector == "private" else cfg["test_pct_public"]
    if h < test:
        return "test"
    if h < test + cfg["val_pct"]:
        return "val"
    return "train"


def is_attachment_only(p: JobPosting) -> bool:
    t = p.qualification.strip()
    return len(t) < 200 and bool(ATTACH_ONLY.search(t))


# ---------- 로드 ----------
def load_postings() -> list[JobPosting]:
    posts: list[JobPosting] = []
    alio = AlioSource(api_key="unused")
    raw = path("raw_alio")
    if raw.exists():
        for line in raw.read_text(encoding="utf-8").splitlines():
            posts.append(alio.to_posting(json.loads(line)))
    priv_txt = path("raw_private")
    priv_jsonl = priv_txt.with_suffix(".jsonl")
    src = ManualSource(priv_txt)
    if priv_jsonl.exists():
        posts += [src.to_posting(json.loads(l)) for l in priv_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
    elif priv_txt.exists():
        posts += [src.to_posting(r) for r in src.fetch(10_000)]
    return posts


# ---------- 실행 ----------
def run() -> dict:
    cfg = load_config()["preprocess"]
    posts = load_postings()
    stats: dict = {"postings": Counter(), "excluded": Counter(), "removed_lines": Counter(), "sentences": Counter()}
    sentences: list[Sentence] = []
    post_rows = []
    for p in posts:
        stats["postings"][p.sector] += 1
        reason = None
        if p.sector == "public" and is_attachment_only(p):
            reason = "attachment_only"
        elif not (p.qualification or p.preference or p.body).strip():
            reason = "empty"
        split = split_of(p.posting_id, p.sector, cfg)
        post_rows.append({**p.to_dict(), "split": split, "excluded_reason": reason})
        if reason:
            stats["excluded"][reason] += 1
            continue
        n = 0
        for field, text in (("qual", p.qualification), ("pref", p.preference), ("body", p.body)):
            for line in split_lines(text):
                why = classify(line)
                if why:
                    stats["removed_lines"][why] += 1
                    continue
                n += 1
                tag = "social_pref" if SOCIAL.search(line) else "normal"
                sentences.append(Sentence(f"{p.posting_id}#s{n}", p.posting_id, p.sector, field, line, tag, split))

    # 중복 표시: test 와 train/val 을 따로 센다 (test 문장이 train 쪽 첫 등장에 밀려 gold 후보에서 빠지지 않게).
    # 누수 표시: test 에 있는 글자와 같은 train/val 문장은 leak=True → 학습에서 뺀다.
    first: dict[tuple[bool, str], str] = {}
    test_texts = {norm(s.text) for s in sentences if s.split == "test"}
    for s in sentences:
        k = norm(s.text)
        group = (s.split == "test", k)
        if group in first:
            s.dup_of = first[group]
        else:
            first[group] = s.sent_id
        if s.split != "test" and k in test_texts:
            s.leak = True

    for s in sentences:
        key = f"{s.sector}/{s.tag}"
        stats["sentences"][key] += 1
        if s.dup_of is None:
            stats["sentences"][f"{key}/unique"] += 1
        if s.leak:
            stats["sentences"]["leak_removed_from_train"] += 1

    # 저장
    pdir, ldir = path("processed_dir"), path("labeled_dir")
    pdir.mkdir(parents=True, exist_ok=True)
    ldir.mkdir(parents=True, exist_ok=True)
    with open(pdir / "postings.jsonl", "w", encoding="utf-8") as f:
        for r in post_rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    with open(pdir / "sentences.jsonl", "w", encoding="utf-8") as f:
        for s in sentences:
            f.write(json.dumps(s.__dict__, ensure_ascii=False) + "\n")
    splits = {k: sorted(r["posting_id"] for r in post_rows if r["split"] == k and not r["excluded_reason"])
              for k in ("train", "val", "test")}
    (ldir / "splits.json").write_text(json.dumps(splits, ensure_ascii=False, indent=1), encoding="utf-8")

    # 누수 검사: train/val 공고와 test 공고 겹침 0
    assert not (set(splits["test"]) & (set(splits["train"]) | set(splits["val"])))

    report = {k: dict(v) for k, v in stats.items()}
    report["splits"] = {k: len(v) for k, v in splits.items()}
    report["split_by_sector"] = dict(Counter(f"{r['sector']}/{r['split']}" for r in post_rows if not r["excluded_reason"]))
    rdir = path("reports_dir")
    rdir.mkdir(parents=True, exist_ok=True)
    (rdir / "preprocess.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    return report


def main() -> int:
    r = run()
    print("[preprocess] 공고", r["postings"], "| 제외", r["excluded"])
    print("  제거된 줄(사유별)", dict(sorted(r["removed_lines"].items(), key=lambda x: -x[1])))
    print("  문장", r["sentences"])
    print("  분할(공고 수)", r["splits"], r["split_by_sector"])
    print(f"  → {Path('data/processed')}/postings.jsonl, sentences.jsonl · data/labeled/splits.json · reports/preprocess.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
