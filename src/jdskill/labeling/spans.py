"""라벨 표현 변환 (D-011).

[개념] 왜 문자 위치(span)로 저장하나
  LLM은 "Python"이라는 문자열만 준다. 같은 단어가 두 번 나오면 어느 쪽인지 모르고, 원문에 없는 단어(환각)를
  줄 수도 있다. 그래서 원문에서 실제 위치를 찾아 (start, end) 로 저장하고, 못 찾으면 버린다.

[개념] BIO 태그와 서브워드 정렬
  B-SKILL = 엔티티 시작 토큰, I-SKILL = 이어지는 토큰, O = 엔티티 아님.
  토크나이저는 "PyTorch" 를 "Py", "##Tor", "##ch" 처럼 쪼갠다. offset_mapping 은 각 토큰이 원문 몇~몇 글자인지
  알려 준다. 토큰 범위가 엔티티 범위 안에 있으면 B/I 를 준다. 특수 토큰([CLS],[SEP])은 -100 으로 손실에서 뺀다.
"""
from __future__ import annotations

LABELS = ["O", "B-SKILL", "I-SKILL", "B-CERT", "I-CERT", "B-EXP", "I-EXP"]
LABEL2ID = {l: i for i, l in enumerate(LABELS)}


def locate(text: str, items: list[dict]) -> tuple[list[dict], list[dict]]:
    """LLM이 준 [{text,label}] → 원문 위치가 확인된 spans, 버린 것.
    같은 문자열이 여러 번 나오면 앞에서부터 차례로 쓴다. 겹치는 span 은 긴 것을 남긴다."""
    spans, dropped, used = [], [], {}
    for it in items:
        s, lab = (it.get("text") or "").strip(), it.get("label")
        if not s or lab not in ("SKILL", "CERT", "EXP"):
            dropped.append({**it, "reason": "bad_item"})
            continue
        start = text.find(s, used.get(s, 0))
        if start < 0:
            start = text.find(s)  # 같은 문자열을 두 번 준 경우
            if start < 0 or any(x["start"] == start and x["end"] == start + len(s) for x in spans):
                dropped.append({**it, "reason": "not_found" if start < 0 else "duplicate"})
                continue
        used[s] = start + len(s)
        spans.append({"start": start, "end": start + len(s), "label": lab, "text": s})
    spans.sort(key=lambda x: (x["start"], -(x["end"] - x["start"])))
    kept: list[dict] = []
    for sp in spans:
        if kept and sp["start"] < kept[-1]["end"]:
            dropped.append({"text": sp["text"], "label": sp["label"], "reason": "overlap"})
            continue
        kept.append(sp)
    return kept, dropped


def bio_labels(offsets: list[tuple[int, int]], spans: list[dict]) -> list[int]:
    """토큰 offset_mapping + spans → 토큰별 라벨 id. 특수 토큰((0,0))은 -100."""
    out = []
    for a, b in offsets:
        if a == b:
            out.append(-100)
            continue
        tag = "O"
        for sp in spans:
            if a < sp["end"] and b > sp["start"]:  # 토큰이 엔티티와 겹침
                tag = ("B-" if a <= sp["start"] else "I-") + sp["label"]
                break
        out.append(LABEL2ID[tag])
    return out


def bio_to_spans(offsets: list[tuple[int, int]], tags: list[str]) -> list[dict]:
    """예측 태그 → spans (추론·평가용)."""
    spans, cur = [], None
    for (a, b), t in zip(offsets, tags):
        if a == b:
            continue
        if t.startswith("B-") or (t.startswith("I-") and (cur is None or cur["label"] != t[2:])):
            if cur:
                spans.append(cur)
            cur = {"start": a, "end": b, "label": t[2:]}
        elif t.startswith("I-") and cur:
            cur["end"] = b
        else:
            if cur:
                spans.append(cur)
            cur = None
    if cur:
        spans.append(cur)
    return spans
