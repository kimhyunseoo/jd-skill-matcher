"""알리오 채용정보 API (공기업). 목록 응답에 지원자격·우대조건 텍스트가 모두 들어 있다.

API 키는 POST body 로 보낸다. 예외 메시지에는 키가 찍히지 않게 scrub 한다 (CLAUDE.md §3).
"""
from __future__ import annotations

import time
from typing import Callable, Iterator, Optional

import httpx

from ..config import load_config, scrub, secret
from .base import JobPosting


class AlioError(RuntimeError):
    pass


def _split(v: object) -> list[str]:
    return [x.strip() for x in str(v or "").split(",") if x.strip() and x.strip() != "None"]


def _clean(v: object) -> str:
    s = str(v or "")
    return "" if s == "None" else s.replace("\r\n", "\n").strip()


class AlioSource:
    name = "alio"

    def __init__(self, http: Optional[httpx.Client] = None, sleep: Callable[[float], None] = time.sleep,
                 api_key: Optional[str] = None):
        self.cfg = load_config()["alio"]
        self.http = http or httpx.Client(timeout=30)
        self.sleep = sleep
        self._key = api_key
        self.total: Optional[int] = None

    def _page(self, page: int, rows: int) -> list[dict]:
        data = {
            "serviceKey": self._key or secret("ALIO_API_KEY"),
            "pageNo": page,
            "numOfRows": rows,
            "ongoingYn": self.cfg["ongoing"],
            "ncsCdLst": self.cfg["ncs"],
        }
        try:
            r = self.http.post(self.cfg["url"], data=data)
            r.raise_for_status()
            j = r.json()
        except Exception as e:  # noqa: BLE001 — URL·키가 섞일 수 있어 메시지를 가린다
            raise AlioError(f"알리오 요청 실패 (page {page}): {type(e).__name__}: {scrub(str(e))[:200]}") from None
        if str(j.get("resultCode")) != "200":
            raise AlioError(f"알리오 오류 (page {page}): {j.get('resultCode')} {scrub(str(j.get('resultMsg')))}")
        self.total = int(j.get("totalCount") or 0)
        return list(j.get("result") or [])

    def fetch(self, limit: int) -> Iterator[dict]:
        rows = int(self.cfg["rows_per_page"])
        page, n = 1, 0
        while n < limit:
            items = self._page(page, rows)
            if not items:
                return
            for it in items:
                if n >= limit:
                    return
                yield it
                n += 1
            page += 1
            self.sleep(float(self.cfg["delay_s"]))

    def to_posting(self, raw: dict) -> JobPosting:
        pref = "\n".join(p for p in (_clean(raw.get("prefCondCn")), _clean(raw.get("prefCn"))) if p)
        return JobPosting(
            posting_id=f"alio_{raw.get('recrutPblntSn')}",
            sector="public",
            org=_clean(raw.get("instNm")),
            title=_clean(raw.get("recrutPbancTtl")),
            qualification=_clean(raw.get("aplyQlfcCn")),
            preference=pref,
            ncs=_split(raw.get("ncsCdNmLst")),
            edu=_split(raw.get("acbgCondNmLst")),
            region=_split(raw.get("workRgnNmLst")),
            start=_clean(raw.get("pbancBgngYmd")),
            end=_clean(raw.get("pbancEndYmd")),
            url=_clean(raw.get("srcUrl")),
        )
