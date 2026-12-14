"""LocalSource: data/postings/*.txt (front-matter + 본문). 키 없이 데모·평가용."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml

from ..config import path_of
from ..schemas import JobPosting


def parse_posting_file(path: Path) -> JobPosting:
    text = path.read_text(encoding="utf-8")
    meta: dict = {}
    body = text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        meta = yaml.safe_load(fm) or {}
    collected = meta.get("collected_at") or date.today()
    return JobPosting(
        id=str(meta.get("id") or path.stem),
        company=str(meta.get("company", "")),
        title=str(meta.get("title", path.stem)),
        raw_text=body.strip(),
        source=str(meta.get("source", "local")),
        url=str(meta.get("url") or ""),
        collected_at=collected,
        keywords=list(meta.get("keywords") or []),
        source_note=meta.get("note"),
    )


class LocalSource:
    name = "local"

    def __init__(self, cfg: dict, *, sample: bool = False, directory: str | Path | None = None):
        self.name = "sample" if sample else "local"
        self.dir = Path(directory) if directory else path_of(cfg, "postings_sample_dir" if sample else "postings_dir")

    def fetch(self, role: str, limit: int) -> list[JobPosting]:
        """폴더의 공고를 읽는다. role 은 로컬 파일이 이미 그 직무로 모은 것이라 보고 거르지 않는다."""
        files = sorted(self.dir.glob("*.txt"))[:limit]
        return [parse_posting_file(f) for f in files]
