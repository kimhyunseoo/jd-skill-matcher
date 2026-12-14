"""NER 예측 경계 후처리 (D-020). 규칙은 PRD §8 경계 규칙("원문 그대로의 최소 구간")을 코드로 옮긴 것.

baseline 평가에서 본 오류: "G-TELP Level2의"(조사), "TOEFL 550점(PBT)"(괄호), "운전면허증"(접미사),
"T"/"직"(한 글자 조각), "6급"→EXP(기간이 아닌 숫자).
"""
from __future__ import annotations

import re

TRAIL_PAREN = re.compile(r"\s*[\(\[（][^\)\]）]*[\)\]）]?\s*$")
TRAIL_PUNCT = re.compile(r"[\s,.:;·/\-~)\]（(]+$")
LEAD_PUNCT = re.compile(r"^[\s,.:;·/\-~(\[]+")
PARTICLE = re.compile(r"(?<=[A-Za-z0-9+#.])(의|을|를|은|는|이|가|와|과|로|으로|에|에서|도|및)$")
CERT_SUFFIX = re.compile(r"(?<=면허)증$|(?<=자격)증$")
EXP_OK = re.compile(r"\d+\s*(년|개월|일)|신입|경력\s*무관|경력")


def clean_span(text: str, sp: dict) -> dict | None:
    s, e = sp["start"], sp["end"]
    for _ in range(3):
        frag = text[s:e]
        new = TRAIL_PAREN.sub("", frag)
        new = TRAIL_PUNCT.sub("", new)
        new = PARTICLE.sub("", new)
        if sp["label"] == "CERT":
            new = CERT_SUFFIX.sub("", new)
        lead = len(frag) - len(LEAD_PUNCT.sub("", frag))
        if new == frag and lead == 0:
            break
        e = s + len(new)
        s += lead if lead < len(new) else 0
    frag = text[s:e]
    if len(frag.strip()) <= 1:
        return None
    if sp["label"] == "EXP" and not EXP_OK.search(frag):
        return None
    return {**sp, "start": s, "end": e, "text": frag}


def clean(text: str, spans: list[dict]) -> list[dict]:
    return [c for c in (clean_span(text, sp) for sp in spans) if c]
