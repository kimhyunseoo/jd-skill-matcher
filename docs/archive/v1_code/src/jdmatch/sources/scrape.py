"""ScrapeSource (D-019): 사람인 API가 준 공고의 상세 페이지 본문만 소량·천천히 가져온다.

지키는 조건 (CLAUDE.md §6)
- 목록은 API로만. 상세 URL만 요청. robots.txt 확인.
- 실행당 max_per_run 건, 요청 간격 delay_s 초 이상, HTML은 data/cache/scrape/ 에 저장해 재요청 안 함.
- 본문이 짧으면(이미지 공고) skipped_image_only.
TODO(ai): 실제 상세 페이지 1건으로 detail_url 과 본문 영역 선택자를 확인 (현재는 페이지 전체 텍스트).
"""
from __future__ import annotations

import re
import time
import urllib.robotparser
from datetime import date
from typing import Callable, Optional
from urllib.parse import parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup

from ..config import path_of
from ..schemas import FetchStatus, JobPosting


def html_to_text(html: str) -> tuple[str, bool]:
    """(본문 텍스트, 이미지 포함 여부)."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "head"]):
        tag.decompose()
    has_img = soup.find("img") is not None
    text = soup.get_text("\n")
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    return "\n".join(ln for ln in lines if ln), has_img


def rec_idx_from_url(url: str) -> Optional[str]:
    q = parse_qs(urlparse(url).query)
    return (q.get("rec_idx") or [None])[0]


class ScrapeSource:
    name = "scrape"

    def __init__(
        self,
        cfg: dict,
        *,
        api_source=None,
        http: Optional[httpx.Client] = None,
        sleep: Callable[[float], None] = time.sleep,
        robots: Optional[urllib.robotparser.RobotFileParser] = None,
    ):
        c = cfg["sources"]["scrape"]
        self.max_per_run: int = c["max_per_run"]
        self.delay_s: float = c["delay_s"]
        self.min_chars: int = c["min_text_chars"]
        self.ua: str = c["user_agent"]
        self.detail_url: str = c["detail_url"]
        self.cache = path_of(cfg, "cache_dir") / "scrape"
        self.cfg = cfg
        self._api = api_source
        self.http = http or httpx.Client(timeout=20, headers={"User-Agent": self.ua}, follow_redirects=True)
        self.sleep = sleep
        self._robots = robots
        self._last_request: float = 0.0

    # ---------- 공개 API ----------
    def fetch(self, role: str, limit: int) -> list[JobPosting]:
        """API로 공고를 찾고, 각 공고의 본문을 채운다."""
        if self._api is None:
            from .saramin_api import SaraminApiSource

            self._api = SaraminApiSource(self.cfg)
        metas = self._api.fetch(role, min(limit, self.max_per_run))
        return [self.fill_body(p) for p in metas]

    def from_urls(self, urls: list[str]) -> list[JobPosting]:
        """API 키가 없을 때: 사용자가 준 공고 URL만 가져온다."""
        out = []
        for url in urls[: self.max_per_run]:
            rid = rec_idx_from_url(url)
            if not rid:
                raise ValueError(f"rec_idx 가 없는 URL: {url}")
            p = JobPosting(
                id=f"saramin_{rid}", company="", title="(제목 미확인)", source="scrape",
                url=url, collected_at=date.today(),
            )
            out.append(self.fill_body(p))
        return out

    def fill_body(self, posting: JobPosting) -> JobPosting:
        rid = posting.id.removeprefix("saramin_")
        url = self.detail_url.format(id=rid)
        try:
            html = self._get_cached(rid, url)
        except Exception as e:  # noqa: BLE001 — 한 건 실패로 전체를 멈추지 않는다
            return posting.model_copy(update={"fetch_status": FetchStatus.failed, "source_note": f"scrape 실패: {e}"})
        text, has_img = html_to_text(html)
        if len(text) < self.min_chars:
            status = FetchStatus.skipped_image_only if has_img else FetchStatus.failed
            return posting.model_copy(update={"fetch_status": status, "source": "scrape"})
        return posting.model_copy(update={"raw_text": text, "fetch_status": FetchStatus.ok, "source": "scrape"})

    # ---------- 내부 ----------
    def _allowed(self, url: str) -> bool:
        if self._robots is None:
            p = urlparse(url)
            rp = urllib.robotparser.RobotFileParser()
            r = self.http.get(f"{p.scheme}://{p.netloc}/robots.txt")
            rp.parse(r.text.splitlines())
            self._robots = rp
        return self._robots.can_fetch(self.ua, url)

    def _get_cached(self, rid: str, url: str) -> str:
        f = self.cache / f"{rid}.html"
        if f.exists():
            return f.read_text(encoding="utf-8")
        if not self._allowed(url):
            raise PermissionError(f"robots.txt 가 막은 경로: {url}")
        wait = self.delay_s - (time.monotonic() - self._last_request)
        if self._last_request and wait > 0:
            self.sleep(wait)
        r = self.http.get(url)
        self._last_request = time.monotonic()
        r.raise_for_status()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(r.text, encoding="utf-8")
        return r.text
