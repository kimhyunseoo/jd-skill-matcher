"""M3 silver 라벨링 (teacher = OpenAI, D-015). 실행: 프로젝트 루트, venv, .env(OPENAI_API_KEY)

    python -m jdskill.labeling.llm_label --limit 40      # 품질 확인용 샘플
    python -m jdskill.labeling.llm_label                 # 전체 (이어서 실행 가능)

입력  data/processed/sentences.jsonl  (tag=normal, 중복·누수 제외)
출력  data/labeled/silver.jsonl    train/val 문장 → NER 학습용
      data/labeled/llm_test.jsonl  test 문장 → ① gold 검수 초안 ② LLM 기준선 예측 (학습에 절대 안 씀)
      reports/label_silver.json    토큰·비용·시간·버린 엔티티 비율

[개념] teacher-student 증류
  큰 LLM(teacher)이 문장마다 라벨을 달아 주고(silver = 사람이 검수하지 않은 라벨), 작은 NER(student)이
  그걸 배운다. 사람은 test 문장만 검수(gold)해서 둘 다 공정하게 채점한다.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

from ..config import load_config, path, scrub, secret
from .spans import locate

PROMPT_DIR = Path(__file__).parent / "prompts"
BATCH = 20

SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "entities": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "text": {"type": "string"},
                                "label": {"type": "string", "enum": ["SKILL", "CERT", "EXP"]},
                            },
                            "required": ["text", "label"],
                            "additionalProperties": False,
                        },
                    },
                },
                "required": ["id", "entities"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def targets() -> list[dict]:
    rows = [json.loads(l) for l in (path("processed_dir") / "sentences.jsonl").read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if r["tag"] == "normal" and r["dup_of"] is None and not r["leak"]]


def label_batch(client, model: str, system: str, batch: list[dict]) -> tuple[list[dict], dict]:
    user = "\n".join(f"{i}. {r['text']}" for i, r in enumerate(batch))
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_schema", "json_schema": {"name": "ner", "schema": SCHEMA, "strict": True}},
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
    )
    dt = time.perf_counter() - t0
    got = {it["id"]: it["entities"] for it in json.loads(resp.choices[0].message.content)["items"]}
    out = []
    for i, r in enumerate(batch):
        spans, dropped = locate(r["text"], got.get(i, []))
        out.append({k: r[k] for k in ("sent_id", "posting_id", "sector", "field", "split", "text")}
                   | {"entities": spans, "dropped": dropped})
    u = resp.usage
    return out, {"in": u.prompt_tokens, "out": u.completion_tokens, "sec": dt, "n": len(batch)}


def run(limit: int | None, workers: int) -> dict:
    cfg = load_config()["teacher"]
    from openai import OpenAI

    client = OpenAI(api_key=secret("OPENAI_API_KEY"), max_retries=5)
    system = (PROMPT_DIR / f"{cfg['prompt_version']}.md").read_text(encoding="utf-8")
    ldir = path("labeled_dir")
    files = {"train": ldir / "silver.jsonl", "val": ldir / "silver.jsonl", "test": ldir / "llm_test.jsonl"}
    done = set()
    for f in set(files.values()):
        if f.exists():
            done |= {json.loads(l)["sent_id"] for l in f.read_text(encoding="utf-8").splitlines() if l.strip()}

    todo = [r for r in targets() if r["sent_id"] not in done]
    # 샘플 모드: 공공·사기업, test·train 이 고루 섞이게
    if limit:
        todo = sorted(todo, key=lambda r: (r["sector"] == "public", r["split"] != "test", hashlib.md5(r["sent_id"].encode()).hexdigest()))[:limit]
    batches = [todo[i:i + BATCH] for i in range(0, len(todo), BATCH)]
    print(f"[label] 대상 {len(todo)}문장 (이미 완료 {len(done)}) · {len(batches)}회 호출 · 모델 {cfg['model']}", flush=True)

    lock, usage, fails = Lock(), {"in": 0, "out": 0, "sec": 0.0, "n": 0, "calls": 0}, 0
    handles = {f: open(f, "a", encoding="utf-8") for f in set(files.values())}
    t0 = time.perf_counter()
    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(label_batch, client, cfg["model"], system, b) for b in batches]
            for k, fu in enumerate(as_completed(futs), 1):
                try:
                    rows, u = fu.result()
                except Exception as e:  # noqa: BLE001
                    fails += 1
                    print(f"  ! 배치 실패: {type(e).__name__}: {scrub(str(e))[:150]}", file=sys.stderr)
                    continue
                with lock:
                    for r in rows:
                        r |= {"labeler": cfg["model"], "prompt_version": cfg["prompt_version"]}
                        handles[files[r["split"]]].write(json.dumps(r, ensure_ascii=False) + "\n")
                    for key in ("in", "out", "sec", "n"):
                        usage[key] += u[key]
                    usage["calls"] += 1
                if k % 20 == 0:
                    print(f"  {k}/{len(batches)} 배치…", flush=True)
    finally:
        for h in handles.values():
            h.close()
    wall = time.perf_counter() - t0
    cost = usage["in"] / 1e6 * cfg["price_per_1m_input"] + usage["out"] / 1e6 * cfg["price_per_1m_output"]
    return {**usage, "failed_batches": fails, "wall_sec": round(wall, 1), "cost_usd": round(cost, 4),
            "model": cfg["model"], "prompt_version": cfg["prompt_version"]}


def summarize() -> dict:
    ldir = path("labeled_dir")
    stats: dict = {}
    for name in ("silver.jsonl", "llm_test.jsonl"):
        f = ldir / name
        if not f.exists():
            continue
        rows = [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
        ents = sum(len(r["entities"]) for r in rows)
        drop = sum(len(r["dropped"]) for r in rows)
        by = {}
        for r in rows:
            for e in r["entities"]:
                by[e["label"]] = by.get(e["label"], 0) + 1
        stats[name] = {"sentences": len(rows), "with_entity": sum(1 for r in rows if r["entities"]),
                       "entities": ents, "by_label": by, "dropped": drop,
                       "dropped_ratio": round(drop / max(ents + drop, 1), 4),
                       "by_sector": {s: sum(1 for r in rows if r["sector"] == s) for s in ("public", "private")}}
    return stats


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jdskill.labeling.llm_label")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    run_stats = run(a.limit, a.workers)
    per1k = run_stats["cost_usd"] / max(run_stats["n"], 1) * 1000
    print(f"[label] {run_stats['n']}문장 · {run_stats['calls']}회 · 실패 {run_stats['failed_batches']} · "
          f"{run_stats['wall_sec']}s · ${run_stats['cost_usd']} (1,000문장당 ${per1k:.4f})")
    summary = summarize()
    for k, v in summary.items():
        print(f"  {k}: {v}")
    rdir = path("reports_dir")
    log = rdir / "label_silver.json"
    hist = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {"runs": []}
    hist["runs"].append(run_stats)
    hist["summary"] = summary
    log.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
