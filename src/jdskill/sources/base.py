"""수집 계층 (D-006). 어떤 소스든 같은 JobPosting 을 돌려준다."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Iterator, Protocol


@dataclass
class JobPosting:
    posting_id: str            # "alio_123", "private_007"
    sector: str                # public | private
    org: str
    title: str
    qualification: str         # 지원자격 (NER 대상)
    preference: str            # 우대조건 (NER 대상)
    body: str = ""             # 사기업 본문 전체 (지원자격/우대 구분이 없을 때)
    ncs: list[str] = field(default_factory=list)
    edu: list[str] = field(default_factory=list)
    region: list[str] = field(default_factory=list)
    start: str = ""
    end: str = ""
    url: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


class JobSource(Protocol):
    name: str

    def fetch(self, limit: int) -> Iterator[dict]:
        """원본 레코드(dict)를 limit 개까지 낸다. raw 저장용."""
        ...

    def to_posting(self, raw: dict) -> JobPosting:
        """원본 레코드 → 공통 JobPosting."""
        ...
