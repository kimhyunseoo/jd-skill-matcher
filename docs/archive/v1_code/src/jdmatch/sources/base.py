from __future__ import annotations

from typing import Protocol

from ..schemas import JobPosting


class PostingSource(Protocol):
    name: str

    def fetch(self, role: str, limit: int) -> list[JobPosting]:
        """목표 직무(role)에 맞는 공고를 최대 limit 개 가져온다."""
        ...


def get_source(cfg: dict, name: str | None = None) -> PostingSource:
    name = name or cfg["sources"]["default"]
    if name == "local":
        from .local import LocalSource

        return LocalSource(cfg)
    if name == "sample":
        from .local import LocalSource

        return LocalSource(cfg, sample=True)
    if name == "saramin":
        from .saramin_api import SaraminApiSource

        return SaraminApiSource(cfg)
    if name == "scrape":
        from .scrape import ScrapeSource

        return ScrapeSource(cfg)
    raise ValueError(f"알 수 없는 소스: {name} (local | sample | saramin | scrape)")
