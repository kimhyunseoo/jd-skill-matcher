"""배포용 데이터 만들기 (D-025). 실행: 프로젝트 루트, venv

    python scripts/build_deploy_data.py

data/processed 의 extracted.jsonl·sentences.jsonl 은 사기업 공고 문장 원문이 있어 커밋하지 않는다 (D-018).
앱이 실제로 쓰는 것만 data/deploy/ 에 남긴다:
  - extracted.jsonl : 공고 메타(기관·제목·링크) + 추출 엔티티(역량 이름)
  - sent_meta.jsonl : 문장 ID → field(필수/우대) · or(“또는” 류 문장 여부). 문장 원문은 없음
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from jdskill.matching import OR_HINT  # noqa: E402

SRC = ROOT / "data" / "processed"
OUT = ROOT / "data" / "deploy"


def read(f: Path) -> list[dict]:
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> None:
    posts = read(SRC / "extracted.jsonl")
    used = {e["sent_id"] for p in posts for e in p["entities"]}
    sents = {r["sent_id"]: r for r in read(SRC / "sentences.jsonl") if r["sent_id"] in used}

    OUT.mkdir(parents=True, exist_ok=True)
    keep = ("posting_id", "sector", "org", "title", "url", "end", "entities")
    with (OUT / "extracted.jsonl").open("w", encoding="utf-8") as f:
        for p in posts:
            f.write(json.dumps({k: p[k] for k in keep}, ensure_ascii=False) + "\n")
    with (OUT / "sent_meta.jsonl").open("w", encoding="utf-8") as f:
        for sid in sorted(sents):
            r = sents[sid]
            f.write(json.dumps({"sent_id": sid, "field": r.get("field", "qual"),
                                "or": bool(OR_HINT.search(r["text"]))}, ensure_ascii=False) + "\n")
    print(f"공고 {len(posts)} · 엔티티 문장 {len(sents)} → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
