"""🤖 AI 구역 — 학습 데이터 생성 (F9 2단계, D-024).

교사 모델(기본 NIM 70B)이 사용자 구현 추출기(extract/)로 공고를 추출 → 검증 통과분만 학습 데이터로 저장.

실행: 프로젝트 루트, venv, 공고가 DB에 수집돼 있어야 함 (pipeline fetch), 교사가 nim이면 NIM_API_KEY 필요
    python -m train.make_dataset --teacher nim

출력: train/out/dataset/{train,val}.jsonl, report.json
  각 줄: {"posting_id": ..., "messages": [system, user, assistant(JSON)]}
  → 학생 모델은 "같은 프롬프트(ext-vN)를 받으면 교사와 같은 JSON을 내도록" 학습한다.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

import yaml
from pydantic import ValidationError

from jdmatch import db
from jdmatch.config import ROOT, ConfigError, load_config, path_of
from jdmatch.llm import LLMClient
from jdmatch.llm.client import parse_json_text
from jdmatch.schemas import FetchStatus, JobPosting

LABELS_DIR = ROOT / "eval" / "labels" / "extraction"


def gold_posting_ids(labels_dir: Path = LABELS_DIR) -> set[str]:
    """평가용 정답 공고 id (학습에서 제외)."""
    ids = set()
    for f in labels_dir.glob("*.yaml"):
        if f.name.startswith("_"):
            continue
        data = yaml.safe_load(f.read_text(encoding="utf-8")) or {}
        ids.add(str(data.get("posting_id") or f.stem))
    return ids


def make_example(posting: JobPosting, client: LLMClient, cfg: dict, max_unmatched_ratio: float) -> tuple[dict | None, str]:
    """(학습 예시 또는 None, 사유)."""
    from jdmatch.extract.extractor import build_messages, check_source_spans, to_requirements
    from jdmatch.extract.output_schema import ExtractionOutput

    messages = build_messages(posting, cfg)
    try:
        raw = client.chat(messages, json_schema=ExtractionOutput.model_json_schema())
        output = ExtractionOutput.model_validate(parse_json_text(raw))
    except (ValidationError, json.JSONDecodeError) as e:
        return None, f"schema_invalid: {type(e).__name__}"
    reqs = to_requirements(output, posting, cfg["versions"]["extractor"])
    if not reqs:
        return None, "empty"
    unmatched = check_source_spans(reqs, posting.raw_text)
    if len(unmatched) / len(reqs) > max_unmatched_ratio:
        return None, f"span_mismatch {len(unmatched)}/{len(reqs)}"
    answer = json.dumps(output.model_dump(mode="json"), ensure_ascii=False)
    return {"posting_id": posting.id, "messages": [*messages, {"role": "assistant", "content": answer}]}, "ok"


def main(argv: list[str] | None = None) -> int:
    cfg = load_config()
    ap = argparse.ArgumentParser(prog="train.make_dataset")
    ap.add_argument("--teacher", default=cfg["llm"]["teacher"], help="교사 백엔드 (nim | ollama)")
    ap.add_argument("--val-ratio", type=float, default=0.1)
    ap.add_argument("--max-unmatched-ratio", type=float, default=0.1, help="원문에 없는 인용 비율 허용치")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "train" / "out" / "dataset"))
    args = ap.parse_args(argv)

    conn = db.connect(path_of(cfg, "db"))
    postings = [p for p in db.load(conn, "postings") if p.fetch_status == FetchStatus.ok and p.raw_text]
    gold = gold_posting_ids()
    excluded = sorted(p.id for p in postings if p.id in gold)
    postings = [p for p in postings if p.id not in gold]
    print(f"[dataset] 본문 있는 공고 {len(postings) + len(excluded)}개, 평가 정답이라 제외 {len(excluded)}개: {excluded}")
    if not postings:
        print("[dataset] 학습할 공고가 없습니다. 먼저 pipeline fetch 로 공고를 수집하세요.", file=sys.stderr)
        return 1

    try:
        client = LLMClient(cfg, backend=args.teacher)
    except ConfigError as e:
        print(f"[dataset] 설정 필요 → {e}", file=sys.stderr)
        return 3

    examples, reasons = [], {}
    for i, p in enumerate(postings, 1):
        try:
            ex, why = make_example(p, client, cfg, args.max_unmatched_ratio)
        except NotImplementedError as e:
            print(f"[dataset] 멈춤 → 미구현: src/jdmatch/extract/ ({e})", file=sys.stderr)
            return 2
        reasons[why.split()[0].split(":")[0]] = reasons.get(why.split()[0].split(":")[0], 0) + 1
        if ex:
            examples.append(ex)
        print(f"  {i}/{len(postings)} {p.id}: {why}")

    random.Random(args.seed).shuffle(examples)
    n_val = max(1, int(len(examples) * args.val_ratio)) if len(examples) >= 10 else 0
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("val", examples[:n_val]), ("train", examples[n_val:])):
        with open(out / f"{name}.jsonl", "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    report = {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "teacher": {"backend": client.backend, "model": client.chat_model},
        "prompt_version": cfg["versions"]["extractor"],
        "n_postings": len(postings), "n_train": len(examples) - n_val, "n_val": n_val,
        "excluded_gold": excluded, "reasons": reasons, "llm_calls": client.calls,
    }
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[dataset] train {report['n_train']} · val {n_val} · 사유 {reasons} → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
