"""M4 gold 검수 도구 (D-012: 공기업 40 + 사기업 60 문장). 실행: 프로젝트 루트, venv

    python -m jdskill.labeling.gold make    # llm_test.jsonl → data/labeled/gold_review.txt (검수용 초안)
    (gold_review.txt 를 편집기로 열어 고친다)
    python -m jdskill.labeling.gold load    # gold_review.txt → data/labeled/gold.jsonl (검증 포함)

검수 파일 형식 — 한 줄에 한 문장, 엔티티는 [원문|라벨]:
    alio_123#s4	[정보처리기사|CERT] 자격증 소지자 우대
    private_007#s2	[Python|SKILL] 또는 [Java|SKILL] 개발 [3년 이상|EXP]
  · 틀린 엔티티는 대괄호와 |라벨 을 지운다. 빠진 엔티티는 [ ... |라벨] 로 감싼다.
  · 괄호 밖 글자는 바꾸지 않는다 (load 가 원문과 글자를 비교해 다르면 그 줄 번호를 알려 준다).
  · 다 본 줄 맨 앞에 'v ' 를 붙이면 검수 완료로 센다 (선택).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime

from ..config import path

MARK = re.compile(r"\[([^\[\]|]+)\|(SKILL|CERT|EXP)\]")
QUOTA = {"public": 40, "private": 60}


def render(text: str, spans: list[dict]) -> str:
    out, i = [], 0
    for sp in sorted(spans, key=lambda s: s["start"]):
        out += [text[i:sp["start"]], f"[{text[sp['start']:sp['end']]}|{sp['label']}]"]
        i = sp["end"]
    out.append(text[i:])
    return "".join(out)


def parse(marked: str) -> tuple[str, list[dict]]:
    text, spans, i = [], [], 0
    pos = 0
    for m in MARK.finditer(marked):
        text.append(marked[i:m.start()])
        pos += m.start() - i
        ent = m.group(1)
        spans.append({"start": pos, "end": pos + len(ent), "label": m.group(2), "text": ent})
        text.append(ent)
        pos += len(ent)
        i = m.end()
    text.append(marked[i:])
    return "".join(text), spans


def make() -> int:
    rows = [json.loads(l) for l in (path("labeled_dir") / "llm_test.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rows.sort(key=lambda r: hashlib.md5(r["sent_id"].encode()).hexdigest())
    picked = []
    for sector, n in QUOTA.items():
        picked += [r for r in rows if r["sector"] == sector][:n]
    out = path("labeled_dir") / "gold_review.txt"
    if out.exists():
        print(f"[gold] {out.name} 가 이미 있습니다. 검수 내용을 지우지 않도록 멈춥니다.")
        return 1
    out.write_text("\n".join(f"{r['sent_id']}\t{render(r['text'], r['entities'])}" for r in picked) + "\n", encoding="utf-8")
    by = {s: sum(1 for r in picked if r["sector"] == s) for s in QUOTA}
    print(f"[gold] 검수 초안 {len(picked)}문장 {by} → {out}")
    return 0


def load() -> int:
    src = {json.loads(l)["sent_id"]: json.loads(l) for l in
           (path("labeled_dir") / "llm_test.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    lines = (path("labeled_dir") / "gold_review.txt").read_text(encoding="utf-8").splitlines()
    gold, errors, checked = [], [], 0
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        if line.startswith("v "):
            checked += 1
            line = line[2:]
        sid, _, marked = line.partition("\t")
        if sid not in src:
            errors.append(f"{n}행: 모르는 sent_id {sid}")
            continue
        text, spans = parse(marked)
        if text != src[sid]["text"]:
            errors.append(f"{n}행: 괄호 밖 글자가 원문과 다릅니다 ({sid})")
            continue
        r = src[sid]
        gold.append({k: r[k] for k in ("sent_id", "posting_id", "sector", "field", "split", "text")} |
                    {"entities": spans, "llm_entities": r["entities"], "reviewed_by": "user",
                     "reviewed_at": datetime.now().isoformat(timespec="minutes")})
    if errors:
        print("[gold] 고칠 곳:\n  " + "\n  ".join(errors))
        return 1
    out = path("labeled_dir") / "gold.jsonl"
    out.write_text("\n".join(json.dumps(g, ensure_ascii=False) for g in gold) + "\n", encoding="utf-8")
    changed = sum(1 for g in gold if [(e["start"], e["end"], e["label"]) for e in g["entities"]] !=
                  [(e["start"], e["end"], e["label"]) for e in g["llm_entities"]])
    ents = {}
    for g in gold:
        for e in g["entities"]:
            ents[e["label"]] = ents.get(e["label"], 0) + 1
    print(f"[gold] {len(gold)}문장 저장 → {out.name} · 검수 표시 {checked} · LLM 초안에서 고친 문장 {changed} · 엔티티 {ents}")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit(make() if cmd == "make" else load() if cmd == "load" else print(__doc__) or 2)
