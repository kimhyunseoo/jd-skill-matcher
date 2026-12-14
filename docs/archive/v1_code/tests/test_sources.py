import urllib.robotparser
from datetime import date

import httpx

from jdmatch.schemas import Degree, FetchStatus, JobPosting
from jdmatch.sources.saramin_api import SaraminApiSource, parse_job
from jdmatch.sources.scrape import ScrapeSource, html_to_text, rec_idx_from_url

# 명세(oapi.saramin.co.kr/guide/job-search) 기반 가정 응답. 키 발급 후 실제 응답으로 교체할 것.
JOB = {
    "id": "123", "url": "https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=123",
    "company": {"detail": {"name": "회사B"}},
    "position": {
        "title": "AI 엔지니어",
        "experience-level": {"code": 2, "min": 3, "max": 5, "name": "경력 3~5년"},
        "required-education-level": {"code": "8", "name": "대학교졸업(4년)이상"},
    },
    "keyword": "인공지능(AI),Python, 머신러닝",
}


def test_parse_job():
    p = parse_job(JOB, today=date(2026, 12, 11))
    assert p.id == "saramin_123" and p.company == "회사B" and p.title == "AI 엔지니어"
    assert p.eligibility.min_years == 3 and p.eligibility.degree == Degree.bachelor
    assert p.keywords == ["인공지능(AI)", "Python", "머신러닝"]
    assert p.fetch_status == FetchStatus.metadata_only


def test_parse_job_newcomer():
    j = {**JOB, "position": {**JOB["position"], "experience-level": {"code": 1, "name": "신입"}}}
    assert parse_job(j).eligibility.min_years == 0


def test_api_source_with_mock_transport():
    def handler(req):
        assert req.url.params["keywords"] == "AI Engineer" and req.url.params["access-key"] == "k"
        return httpx.Response(200, json={"jobs": {"count": 1, "job": [JOB]}})

    src = SaraminApiSource({"sources": {"saramin": {"base_url": "https://x/job-search"}}},
                           access_key="k", http=httpx.Client(transport=httpx.MockTransport(handler)))
    assert [p.id for p in src.fetch("AI Engineer", 5)] == ["saramin_123"]


def _robots(text):
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(text.splitlines())
    return rp


def test_scrape_caches_waits_and_skips_images(cfg):
    calls, sleeps = [], []
    long_html = "<html><body><div>[자격요건]<br>" + "Python 경험 " * 40 + "</div></body></html>"
    img_html = "<html><body><img src='x.png'></body></html>"

    def handler(req):
        calls.append(str(req.url))
        rid = req.url.params["rec_idx"]
        return httpx.Response(200, text=long_html if rid == "1" else img_html)

    s = ScrapeSource(cfg, http=httpx.Client(transport=httpx.MockTransport(handler)),
                     sleep=sleeps.append, robots=_robots("User-agent: *\nDisallow: /zf_user/recruit/view/"))
    base = dict(company="", title="t", source="saramin", collected_at=date(2026, 12, 11))
    ok = s.fill_body(JobPosting(id="saramin_1", **base))
    img = s.fill_body(JobPosting(id="saramin_2", **base))
    again = s.fill_body(JobPosting(id="saramin_1", **base))
    assert ok.fetch_status == FetchStatus.ok and "[자격요건]" in ok.raw_text
    assert img.fetch_status == FetchStatus.skipped_image_only
    assert again.raw_text == ok.raw_text
    assert len(calls) == 2                 # 세 번째는 캐시
    assert len(sleeps) == 1 and sleeps[0] > 0   # 두 번째 요청 전에 대기


def test_scrape_respects_robots(cfg):
    s = ScrapeSource(cfg, http=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="x"))),
                     sleep=lambda _: None, robots=_robots("User-agent: *\nDisallow: /zf_user/jobs/relay/"))
    p = s.fill_body(JobPosting(id="saramin_9", company="", title="t", source="saramin", collected_at=date(2026, 12, 11)))
    assert p.fetch_status == FetchStatus.failed and "robots" in (p.source_note or "")


def test_helpers():
    assert rec_idx_from_url("https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=55&x=1") == "55"
    text, has_img = html_to_text("<p>a</p><script>x</script><p> b  c </p>")
    assert text == "a\nb c" and not has_img
