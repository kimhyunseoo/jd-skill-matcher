"""M6 평가 하네스. 실행: 프로젝트 루트, venv

    python eval/evaluate.py                    # gold.jsonl 로 LLM(teacher) vs NER(models/ner) 비교
    python eval/evaluate.py --tag lr3e-5       # 설정을 바꿔 다시 돌릴 때 이름표
    python eval/evaluate.py --systems llm      # 모델 없이 LLM만

출력  reports/eval_<시각>_<tag>.json / .md   (지표 + 속도 + 비용 + 데이터 품질 + 오류 사례)

[개념] seqeval 엔티티 단위 strict F1
  문자마다 B-/I-/O 태그를 붙여 정답과 예측을 seqeval 에 넣는다. strict 모드에서는 엔티티의 시작·끝·라벨이
  모두 같아야 정답 1개. "Python" 대신 "Python 활용"을 잡으면 틀린 것(FP 1 + FN 1)으로 센다.
  Precision = 맞힌 예측 / 전체 예측, Recall = 맞힌 정답 / 전체 정답, F1 = 둘의 조화평균.
  micro = 엔티티 전체를 한꺼번에, macro = 라벨별 F1 의 평균 (적은 라벨도 같은 비중).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from seqeval.metrics import classification_report  # noqa: E402
from seqeval.scheme import IOB2  # noqa: E402

from jdskill.config import load_config  # noqa: E402

LABELS = ("SKILL", "CERT", "EXP")


def char_tags(text: str, spans: list[dict]) -> list[str]:
    tags = ["O"] * len(text)
    for s in spans:
        if s["label"] not in LABELS:
            continue
        for i in range(s["start"], s["end"]):
            tags[i] = ("B-" if i == s["start"] else "I-") + s["label"]
    return tags or ["O"]


def score(rows: list[dict], key: str) -> dict:
    if not rows:
        return {}
    y_t = [char_tags(r["text"], r["entities"]) for r in rows]
    y_p = [char_tags(r["text"], r[key]) for r in rows]
    rep = classification_report(y_t, y_p, mode="strict", scheme=IOB2, output_dict=True, zero_division=0)
    out = {lab: {k: round(float(rep[lab][k]), 4) for k in ("precision", "recall", "f1-score", "support")}
           for lab in LABELS if lab in rep}
    for avg in ("micro avg", "macro avg"):
        if avg in rep:
            out[avg.split()[0]] = {k: round(float(rep[avg][k]), 4) for k in ("precision", "recall", "f1-score", "support")}
    return out


def errors(rows: list[dict], key: str, n: int = 12) -> list[dict]:
    out = []
    for r in rows:
        g = {(e["start"], e["end"], e["label"]) for e in r["entities"]}
        p = {(e["start"], e["end"], e["label"]) for e in r[key]}
        if g != p:
            t = r["text"]
            # 사기업 문장 원문은 리포트에 남기지 않는다 (D-018, D-022). 엔티티 이름만 남김.
            shown = "(사기업 문장 비공개)" if r["sent_id"].startswith("private_") else t
            out.append({"sent_id": r["sent_id"], "text": shown,
                        "missed": [f"{t[a:b]}/{l}" for a, b, l in sorted(g - p)],
                        "wrong": [f"{t[a:b]}/{l}" for a, b, l in sorted(p - g)]})
    return out[:n]


def llm_speed_cost() -> dict:
    """teacher 라벨링 실행 기록에서 순차 기준 속도와 비용 (gold 초안 = 같은 실행의 출력)."""
    f = ROOT / "reports" / "label_silver.json"
    if not f.exists():
        return {}
    run = json.loads(f.read_text(encoding="utf-8"))["runs"][-1]
    return {"sent_per_sec": round(run["n"] / run["sec"], 2),            # 호출 지연 합계 기준 (병렬 없음)
            "sent_per_sec_parallel": round(run["n"] / run["wall_sec"], 2),  # 8개 동시 호출
            "cost_per_1k_usd": round(run["cost_usd"] / run["n"] * 1000, 4), "model": run["model"],
            "prompt_version": run["prompt_version"]}


def run_ner(rows: list[dict], model_dir: Path, postprocess: bool) -> dict:
    from jdskill.ner.predict import NerModel

    m = NerModel(model_dir)
    m.predict([rows[0]["text"]])  # 워밍업
    t0 = time.perf_counter()
    preds = m.predict([r["text"] for r in rows], postprocess=postprocess)
    sec = time.perf_counter() - t0
    for r, p in zip(rows, preds):
        r["ner_entities"] = p
    info = {"sent_per_sec": round(len(rows) / sec, 2), "cost_per_1k_usd": 0.0, "device": "cpu", "postprocess": postprocess}
    log = model_dir / "train_log.json"
    if log.exists():
        tl = json.loads(log.read_text(encoding="utf-8"))
        info["train"] = {k: tl.get(k) for k in ("model", "lr", "epochs", "batch", "max_len", "seed", "n_train", "n_val", "val", "trained_at")}
    return info


def to_md(rep: dict) -> str:
    L = [f"# 평가 리포트 {rep['created']} ({rep['tag']})", "",
         f"gold: {rep['gold']['sentences']}문장 (공기업 {rep['gold']['public']} · 사기업 {rep['gold']['private']}), "
         f"엔티티 {rep['gold']['entities']}", ""]
    for sysname, info in rep["systems"].items():
        L += [f"## {sysname}", ""]
        meta = {k: v for k, v in info.items() if k not in ("scores", "errors", "train")}
        L += [f"- {k}: {v}" for k, v in meta.items()]
        if info.get("train"):
            L.append(f"- train: {info['train']}")
        L += ["", "| 구분 | 라벨 | P | R | F1 | 정답 수 |", "|---|---|---|---|---|---|"]
        for sector, sc in info["scores"].items():
            for lab, v in sc.items():
                L.append(f"| {sector} | {lab} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1-score']:.3f} | {v['support']} |")
        L += ["", "오류 예 (놓침 / 잘못 잡음):"]
        for e in info["errors"]:
            L.append(f"- `{e['text'][:60]}` — 놓침 {e['missed']} / 잘못 {e['wrong']}")
        L.append("")
    L += ["## 데이터 품질", "", "```json", json.dumps(rep["data_quality"], ensure_ascii=False, indent=1), "```"]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", default=str(ROOT / "data" / "labeled" / "gold.jsonl"))
    ap.add_argument("--model", default=str(ROOT / "models" / "ner"))
    ap.add_argument("--systems", default="llm,ner")
    ap.add_argument("--tag", default="baseline")
    ap.add_argument("--no-postprocess", action="store_true", help="NER 경계 후처리 끄기 (D-020 이전 baseline)")
    a = ap.parse_args(argv)

    rows = [json.loads(l) for l in Path(a.gold).read_text(encoding="utf-8").splitlines() if l.strip()]
    # 누수 검사: gold 문장이 silver(학습)에 없어야 한다
    silver = ROOT / "data" / "labeled" / "silver.jsonl"
    if silver.exists():
        train_ids = {json.loads(l)["sent_id"] for l in silver.read_text(encoding="utf-8").splitlines() if l.strip()}
        train_txt = {json.loads(l)["text"] for l in silver.read_text(encoding="utf-8").splitlines() if l.strip()}
        leak = [r["sent_id"] for r in rows if r["sent_id"] in train_ids or r["text"] in train_txt]
        assert not leak, f"gold 문장이 학습 데이터에 있음: {leak[:5]}"

    systems: dict = {}
    if "llm" in a.systems:
        for r in rows:
            r["llm_pred"] = r["llm_entities"]
        systems["llm"] = {"pred_key": "llm_pred", **llm_speed_cost()}
    if "ner" in a.systems:
        systems["ner"] = {"pred_key": "ner_entities", **run_ner(rows, Path(a.model), not a.no_postprocess)}

    groups = {"all": rows, "public": [r for r in rows if r["sector"] == "public"],
              "private": [r for r in rows if r["sector"] == "private"]}
    for info in systems.values():
        key = info.pop("pred_key")
        info["scores"] = {g: score(rs, key) for g, rs in groups.items() if rs}
        info["errors"] = errors(rows, key)

    dq = {}
    for name in ("preprocess.json", "label_silver.json"):
        f = ROOT / "reports" / name
        if f.exists():
            d = json.loads(f.read_text(encoding="utf-8"))
            dq[name] = d.get("summary", d) if name == "label_silver.json" else d
    rep = {"created": datetime.now().strftime("%Y-%m-%d %H:%M"), "tag": a.tag, "seed": load_config()["seed"],
           "gold": {"sentences": len(rows), "public": len(groups["public"]), "private": len(groups["private"]),
                    "entities": dict(Counter(e["label"] for r in rows for e in r["entities"]))},
           "systems": systems, "data_quality": dq}
    stem = ROOT / "reports" / f"eval_{datetime.now():%m%d_%H%M}_{a.tag}"
    stem.with_suffix(".json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    stem.with_suffix(".md").write_text(to_md(rep), encoding="utf-8")

    print(f"[eval] gold {len(rows)}문장 → {stem.name}.md / .json")
    for name, info in systems.items():
        sc = info["scores"]
        line = " · ".join(f"{g} micro F1 {sc[g]['micro']['f1-score']:.3f}" for g in sc if "micro" in sc[g])
        print(f"  {name:4} {line} | {info.get('sent_per_sec')} 문장/초 | 1,000문장당 ${info.get('cost_per_1k_usd')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
