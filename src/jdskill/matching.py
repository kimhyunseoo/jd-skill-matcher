"""M7 매칭 (PRD §10). NER 이 뽑은 공고 요구 역량 ↔ 내 프로필.

- 정규화: 소문자 + 공백 제거 + data/synonyms.yaml 대표 이름
- EXP: 숫자 연차 추출 → 내 years ≥ 요구면 충족, 신입·경력무관은 충족
- CERT 점수: "TOEIC 700점" 요구에 "TOEIC 850점" 보유면 충족 (이름 같고 내 점수 ≥ 요구)
- OR: "또는 / 중 하나 / 등 / or" 가 있는 문장은 같은 라벨 엔티티를 한 묶음으로, 하나만 충족해도 충족
- 빈도 = 요구한 공고 수, 공고 준비도 = 충족 묶음 / 전체 묶음
- 필수/우대 가중 (D-024): 문장 field qual=필수 1점, pref=우대 0.5점 → 우선순위 = 가중 점수 높은 미충족
- 로드맵 (F10): 목표 공고의 부족 묶음을 1단계 필수 → 2단계 우대, 단계 안은 전체 시장 점수 순
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

import yaml

from .config import ROOT

OR_HINT = re.compile(r"또는|중\s*(하나|1개|한 가지)|\s등\b|등을|등으로|등의|\bor\b|이상의?\s*경험 중", re.I)
SCORE = re.compile(r"(\d+(?:\.\d+)?)\s*점?$")
WEIGHT = {"qual": 1.0, "pref": 0.5}          # 그 외(body 등)는 필수로 본다
PREF_HEAD = re.compile(r"우대|가산|플러스|nice\s*to\s*have|preferred", re.I)
REQ_HEAD = re.compile(r"자격\s*요건|지원\s*자격|응시\s*자격|필수|requirements?|qualifications?", re.I)


@lru_cache(maxsize=1)
def _syn() -> dict[str, str]:
    raw = yaml.safe_load((ROOT / "data" / "synonyms.yaml").read_text(encoding="utf-8")) or {}
    m = {}
    for canon, alts in raw.items():
        key = _key(str(canon))
        m[key] = str(canon)
        for a in alts or []:
            m[_key(str(a))] = str(canon)
    return m


def _key(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def split_score(text: str) -> tuple[str, float | None]:
    """'TOEIC 700점' → ('TOEIC', 700). 점수가 없으면 (text, None)."""
    m = SCORE.search(text.strip())
    if m and re.search(r"[A-Za-z가-힣]", text[: m.start()]):
        return text[: m.start()].strip(), float(m.group(1))
    return text, None


def norm(text: str, label: str = "SKILL") -> str:
    base = split_score(text)[0] if label == "CERT" else text
    k = _key(base)
    return _syn().get(k, k)


def exp_years(text: str) -> float | None:
    """요구 연차. 신입·경력무관 = 0, 숫자 없으면 None."""
    if re.search(r"신입|무관", text):
        return 0.0
    m = re.search(r"(\d+)\s*년", text)
    if m:
        return float(m.group(1))
    m = re.search(r"(\d+)\s*개월", text)
    return float(m.group(1)) / 12 if m else None


@dataclass
class Profile:
    years: float = 0
    skills: list[str] = field(default_factory=list)
    certs: list[str] = field(default_factory=list)

    def __post_init__(self):
        self._skills = {norm(s) for s in self.skills}
        self._certs: dict[str, float | None] = {}
        for c in self.certs:
            name, score = split_score(c)
            self._certs[norm(name, "CERT")] = score

    def has(self, text: str, label: str) -> bool:
        if label == "SKILL":
            return norm(text) in self._skills
        if label == "CERT":
            name, need = split_score(text)
            k = norm(name, "CERT")
            if k not in self._certs:
                return False
            mine = self._certs[k]
            return need is None or (mine is not None and mine >= need)
        need = exp_years(text)
        return need is None or self.years >= need


def requirement_groups(post: dict, sent_text: dict[str, str]) -> list[list[dict]]:
    """공고의 엔티티 → 요구 묶음 목록. OR 문장은 (문장, 라벨) 단위로 묶는다."""
    groups, by_key = [], defaultdict(list)
    for e in post["entities"]:
        txt = sent_text.get(e["sent_id"], "")
        if OR_HINT.search(txt):
            by_key[(e["sent_id"], e["label"])].append(e)
        else:
            groups.append([e])
    groups += list(by_key.values())
    # 같은 공고 안 같은 요구 중복 제거
    seen, out = set(), []
    for g in groups:
        sig = frozenset((norm(e["text"], e["label"]), e["label"]) for e in g)
        if sig not in seen:
            seen.add(sig)
            out.append(g)
    return out


def is_pref(field_: str | None) -> bool:
    return field_ == "pref"


def guess_fields(lines: list[str]) -> list[str]:
    """붙여넣은 공고 줄 → 'qual'/'pref'. 짧은 머리줄([우대사항] 등)이 이후 줄의 기본값을 바꾸고, 줄 안의 '우대'는 그 줄만 우대."""
    cur, out = "qual", []
    for l in lines:
        short = len(l) <= 20
        if short and PREF_HEAD.search(l):
            cur = "pref"
        elif short and REQ_HEAD.search(l):
            cur = "qual"
        out.append("pref" if PREF_HEAD.search(l) else cur)
    return out


def _group_field(g: list[dict], sent_field: dict[str, str]) -> str:
    return "pref" if all(is_pref(sent_field.get(e["sent_id"])) for e in g) else "qual"


def posting_readiness(post: dict, prof: Profile, sent_text: dict[str, str], sent_field: dict[str, str] | None = None) -> dict:
    groups = requirement_groups(post, sent_text)
    met = [any(prof.has(e["text"], e["label"]) for e in g) for g in groups]
    r = {"total": len(groups), "met": sum(met),
         "pct": round(100 * sum(met) / len(groups), 1) if groups else None,
         "missing": [" / ".join(e["text"] for e in g) for g, ok in zip(groups, met) if not ok]}
    if sent_field is not None:
        for kind in ("qual", "pref"):
            idx = [i for i, g in enumerate(groups) if _group_field(g, sent_field) == kind]
            r[kind] = {"total": len(idx), "met": sum(met[i] for i in idx),
                       "missing": [groups[i] for i in idx if not met[i]]}
    return r


def _freq_key(e: dict) -> str | None:
    if e["label"] == "EXP":
        y = exp_years(e["text"])
        if y is None:
            return None
        return "경력 무관/신입" if y == 0 else f"경력 {int(y)}년 이상" if y >= 1 else "경력 1년 미만"
    return norm(e["text"], e["label"])


def roadmap(r: dict, market: list[dict]) -> list[dict]:
    """목표 공고 준비도(posting_readiness + sent_field) + 전체 frequency() → 단계별 할 일.

    1단계 필수 → 2단계 우대. 단계 안에서는 다른 공고들의 가중 점수가 높은 것(어디서나 쓸모 있는 것)부터.
    """
    idx = {(norm(m["역량"], m["라벨"]) if m["라벨"] != "EXP" else m["역량"], m["라벨"]): m for m in market}
    steps = []
    for kind, title, why in (("qual", "1단계 · 필수", "없으면 서류에서 걸려요"), ("pref", "2단계 · 우대", "있으면 차별화돼요")):
        items = []
        for g in r.get(kind, {}).get("missing", []):
            ms = [idx.get((_freq_key(e), e["label"])) for e in g]
            ms = [m for m in ms if m]
            best = max(ms, key=lambda m: m["점수"], default=None)
            items.append({"역량": " / ".join(e["text"] for e in g), "라벨": g[0]["label"],
                          "다른 공고": best["공고 수"] if best else 0, "점수": best["점수"] if best else 0.0})
        items.sort(key=lambda x: (x["라벨"] == "EXP", -x["점수"]))
        if items:
            steps.append({"단계": title, "이유": why, "할 일": items})
    return steps


def frequency(posts: list[dict], prof: Profile, sent_field: dict[str, str] | None = None) -> list[dict]:
    """역량별 요구 공고 수(필수·우대) + 가중 점수 + 충족 여부. EXP 는 연차 구간으로 묶는다.

    sent_field 가 없으면 모두 필수로 본다 (점수 = 공고 수). 결과는 점수 높은 순.
    """
    req, pref, shown = Counter(), Counter(), {}
    sent_field = sent_field or {}
    for p in posts:
        kind_of = {}                       # 이 공고에서 (역량, 라벨) → 가장 강한 field
        for e in p["entities"]:
            k = _freq_key(e)
            if k is None:
                continue
            key = (k, e["label"])
            f = "pref" if is_pref(sent_field.get(e["sent_id"])) else "qual"
            kind_of[key] = "qual" if kind_of.get(key) == "qual" or f == "qual" else "pref"
            shown.setdefault(key, Counter())[e["text"]] += 1
        for key, f in kind_of.items():
            (req if f == "qual" else pref)[key] += 1
    rows = []
    for key in set(req) | set(pref):
        k, lab = key
        name = shown[key].most_common(1)[0][0] if lab != "EXP" else k
        if lab == "EXP":
            ok = prof.years >= (exp_years(k) or 0)
        else:
            ok = prof.has(name, lab) or any(prof.has(t, lab) for t in shown[key])
        n = req[key] + pref[key]
        rows.append({"역량": name, "라벨": lab, "공고 수": n, "필수": req[key], "우대": pref[key],
                     "점수": req[key] * WEIGHT["qual"] + pref[key] * WEIGHT["pref"],
                     "비율(%)": round(100 * n / max(len(posts), 1), 1), "충족": ok})
    rows.sort(key=lambda r: (-r["점수"], -r["공고 수"], r["역량"]))
    return rows
