"""사람인 Job Search API (공식, D-018). 본문 없이 메타데이터만 온다 → fetch_status=metadata_only.

명세: https://oapi.saramin.co.kr/guide/job-search
TODO(ai): 키 발급 후 실제 JSON 응답 1건으로 parse_job 필드 경로를 확인하고 테스트 픽스처를 실제 응답으로 교체.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

import httpx

from ..config import secret
from ..schemas import Degree, Eligibility, FetchStatus, JobPosting


def _text(node: Any) -> str:
    """XML→JSON 변환 형태가 문자열/딕셔너리 둘 다 올 수 있어 이름만 꺼낸다."""
    if node is None:
        return ""
    if isinstance(node, dict):
        return str(node.get("name") or node.get("#text") or "").strip()
    return str(node).strip()


def _company_name(node: Any) -> str:
    """company 는 {"detail": {"name": ..}} 또는 {"name": ..} 형태일 수 있다 (실제 응답으로 확인 필요)."""
    if isinstance(node, dict):
        return _text(node["detail"]) if "detail" in node else _text(node.get("name"))
    return _text(node)


def parse_experience(node: Any) -> Optional[int]:
    """경력 → 최소 연차. 1:신입 3:신입/경력 0:경력무관 → 0, 2:경력 → min (없으면 None)."""
    if not isinstance(node, dict):
        return None
    code = str(node.get("code", ""))
    if code in {"0", "1", "3"}:
        return 0
    if code == "2":
        try:
            m = int(node.get("min") or 0)
        except (TypeError, ValueError):
            return None
        return m if m > 0 else None
    return None


def parse_education(node: Any) -> Optional[Degree]:
    name = _text(node)
    if not name:
        return None
    if "박사" in name:
        return Degree.phd
    if "석사" in name:
        return Degree.master
    if "4년" in name:
        return Degree.bachelor
    if "무관" in name or "고등학교" in name or "2,3년" in name or "초대졸" in name:
        return Degree.none
    return None


def parse_job(job: dict, today: Optional[date] = None) -> JobPosting:
    pos = job.get("position") or {}
    company_name = _company_name(job.get("company"))
    keywords = [k.strip() for k in str(job.get("keyword") or "").split(",") if k.strip()]
    return JobPosting(
        id=f"saramin_{job.get('id')}",
        company=company_name,
        title=_text(pos.get("title")),
        raw_text="",
        source="saramin",
        url=str(job.get("url") or ""),
        collected_at=today or date.today(),
        keywords=keywords,
        eligibility=Eligibility(
            min_years=parse_experience(pos.get("experience-level")),
            degree=parse_education(pos.get("required-education-level")),
            source_span=" / ".join(filter(None, [_text(pos.get("experience-level")), _text(pos.get("required-education-level"))])) or None,
        ),
        fetch_status=FetchStatus.metadata_only,
        source_note=f"saramin api {datetime.now().isoformat(timespec='seconds')}",
    )


class SaraminApiSource:
    name = "saramin"

    def __init__(self, cfg: dict, *, access_key: Optional[str] = None, http: Optional[httpx.Client] = None):
        c = cfg["sources"]["saramin"]
        self.base_url: str = c["base_url"]
        self.default_count: int = c.get("count", 30)
        self._key = access_key
        self.http = http or httpx.Client(timeout=20)

    def fetch(self, role: str, limit: int) -> list[JobPosting]:
        params = {
            "access-key": self._key or secret("SARAMIN_ACCESS_KEY"),
            "keywords": role,
            "count": min(limit, 110),
            "sort": "pd",
            "fields": "expiration-date",
        }
        r = self.http.get(self.base_url, params=params, headers={"Accept": "application/json"})
        r.raise_for_status()
        data = r.json()
        if "result" in data and "jobs" not in data:   # 에러 응답 (명세: code 1~4, 99)
            raise RuntimeError(f"사람인 API 오류: {data['result']}")
        jobs = (data.get("jobs") or {}).get("job") or []
        if isinstance(jobs, dict):
            jobs = [jobs]
        return [parse_job(j) for j in jobs[:limit]]
