"""사람인 Job Search API — 승인 대기 (D-006). 승인 후 구현."""
from __future__ import annotations

from typing import Iterator

from .base import JobPosting


class SaraminSource:
    name = "saramin"

    def fetch(self, limit: int) -> Iterator[dict]:
        # TODO: https://oapi.saramin.co.kr/job-search (access-key = .env SARAMIN_ACCESS_KEY)
        #       응답에 본문이 없으므로 qualification/preference 는 비고, 키워드·경력·학력만 채운다.
        raise NotImplementedError("사람인 API 승인 대기")

    def to_posting(self, raw: dict) -> JobPosting:
        raise NotImplementedError("사람인 API 승인 대기")
