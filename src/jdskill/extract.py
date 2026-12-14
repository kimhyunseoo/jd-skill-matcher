"""M7 준비: 전체 공고 문장에 학습한 NER 을 돌려 공고별 역량을 저장 (화면은 이 파일만 읽는다).
실행: 프로젝트 루트, venv, models/ner 필요

    python -m jdskill.extract

입력  data/processed/sentences.jsonl, postings.jsonl
출력  data/processed/extracted.jsonl   공고 1개 = 1줄 {posting_id, sector, org, title, url, entities[{text,label,sent_id}]}
"""
from __future__ import annotations

import json
import time

from .config import path


def main() -> int:
    from .ner.predict import NerModel

    pdir = path("processed_dir")
    sents = [json.loads(l) for l in (pdir / "sentences.jsonl").read_text(encoding="utf-8").splitlines()]
    sents = [s for s in sents if s["tag"] == "normal"]
    uniq: dict[str, list[dict]] = {}
    for s in sents:
        uniq.setdefault(s["text"], [])
    texts = list(uniq)
    print(f"[extract] 문장 {len(sents)} (고유 {len(texts)}) NER 추론…", flush=True)
    m = NerModel()
    t0 = time.perf_counter()
    for i in range(0, len(texts), 256):
        for t, p in zip(texts[i:i + 256], m.predict(texts[i:i + 256], batch_size=64)):
            uniq[t] = p
        print(f"  {min(i + 256, len(texts))}/{len(texts)}", flush=True)
    sec = time.perf_counter() - t0
    by_post: dict[str, list[dict]] = {}
    for s in sents:
        for e in uniq[s["text"]]:
            by_post.setdefault(s["posting_id"], []).append({"text": e["text"], "label": e["label"], "sent_id": s["sent_id"]})
    posts = [json.loads(l) for l in (pdir / "postings.jsonl").read_text(encoding="utf-8").splitlines()]
    n = 0
    with open(pdir / "extracted.jsonl", "w", encoding="utf-8") as f:
        for p in posts:
            if p["excluded_reason"]:
                continue
            row = {k: p[k] for k in ("posting_id", "sector", "org", "title", "url", "end", "split")} | \
                  {"entities": by_post.get(p["posting_id"], [])}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            n += 1
    print(f"[extract] 공고 {n}개 → extracted.jsonl · {len(texts) / sec:.1f} 문장/초 · {sec:.0f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
