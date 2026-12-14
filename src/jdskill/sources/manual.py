"""사기업 공고 수동 입력 (D-007). data/raw/private_jd.txt — 공고 사이를 --- 줄로만 구분, 나머지는 복붙 그대로.

- 메타 줄(회사: / 직무: / 출처:)은 있으면 쓰고, 없으면 collect 단계에서 LLM이 회사·직무만 채운다 (D-017).
- 본문은 원문 그대로 보존한다 (NER 라벨 위치가 원문 기준이므로).
- [자격요건] / [우대사항] 머리말이 있으면 나눠 담고, 없으면 body 에 통째로 둔다.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator

from .base import JobPosting

META_KEYS = {"회사": "org", "직무": "title", "출처": "url"}
# 머리말은 회사마다 말투가 달라("이런 분들을 찾고 있어요 (지원 자격)", "[이런 경험이 있으시면 더욱 좋아요]")
# 짧은 줄 + 키워드로 판단한다. 번호·글머리로 시작하는 줄은 머리말이 아니라 항목으로 본다.
PREF_KW = re.compile(r"우대|더\s*좋아요|더욱\s*좋아요|있으면\s*좋|플러스|preferred|nice to have|bonus|plus", re.I)
QUAL_KW = re.compile(r"자격|요건|필수\s*(역량|사항)|찾고\s*있어요|이런\s*분|requirements?|qualifications?|must", re.I)
OTHER_KW = re.compile(r"업무|소개|팀|복지|혜택|절차|전형|근무|포지션|회사|제출|서류|참고|안내|responsibilit|what you|benefit|process", re.I)
ITEM_START = re.compile(r"^\s*([-•·*※▶▷○●◦]|\d+[.)]|[①-⑳])")


def header_kind(line: str) -> str | None:
    """머리말이면 'qual' | 'pref' | 'other', 아니면 None."""
    s = line.strip()
    if not s or len(s) > 45 or ITEM_START.match(s):
        return None
    bracketed = s[0] in "[【<■#" or s.endswith((":", "요", "요]", ")", "]"))
    if PREF_KW.search(s):
        return "pref"
    if QUAL_KW.search(s) and (bracketed or len(s) <= 25):
        return "qual"
    if bracketed and OTHER_KW.search(s):
        return "other"
    return None


def split_sections(text: str) -> tuple[str, str]:
    """(지원자격, 우대사항). 머리말이 없으면 ("", "")."""
    qual: list[str] = []
    pref: list[str] = []
    cur = None
    for line in text.splitlines():
        kind = header_kind(line)
        if kind == "qual":
            cur = qual
            continue
        if kind == "pref":
            cur = pref
            continue
        if kind == "other":
            cur = None
            continue
        if cur is not None:
            cur.append(line)
    return "\n".join(qual).strip(), "\n".join(pref).strip()


class ManualSource:
    name = "manual"

    def __init__(self, path: Path):
        self.path = path

    def fetch(self, limit: int) -> Iterator[dict]:
        if not self.path.exists():
            return
        blocks = re.split(r"^\s*---+\s*$", self.path.read_text(encoding="utf-8"), flags=re.M)
        n = 0
        for b in blocks:
            if not b.strip():
                continue
            meta, body = {}, []
            for line in b.strip().splitlines():
                m = re.match(r"^\s*(회사|직무|출처)\s*[:：]\s*(.*)$", line)
                if m and not body:
                    meta[META_KEYS[m.group(1)]] = m.group(2).strip()
                else:
                    body.append(line)
            text = "\n".join(body).strip()
            if "url" not in meta:
                m = re.search(r"https?://\S+", text)
                if m:
                    meta["url"] = m.group(0).rstrip(").,]")
            n += 1
            yield {"idx": n, **meta, "text": text}
            if n >= limit:
                return

    def to_posting(self, raw: dict) -> JobPosting:
        qual, pref = split_sections(raw["text"])
        return JobPosting(
            posting_id=f"private_{raw['idx']:03d}",
            sector="private",
            org=raw.get("org", ""),
            title=raw.get("title", ""),
            qualification=qual,
            preference=pref,
            body="" if (qual or pref) else raw["text"],
            url=raw.get("url", ""),
        )
