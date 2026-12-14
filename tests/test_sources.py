import json

import httpx
import pytest

from jdskill.sources.alio import AlioError, AlioSource
from jdskill.sources.manual import ManualSource, split_sections

ROW = {"recrutPblntSn": "1", "instNm": "기관A", "recrutPbancTtl": "전산직 채용",
       "aplyQlfcCn": "정보처리기사 소지자\r\n경력 3년 이상", "prefCondCn": "장애인", "prefCn": "None",
       "ncsCdNmLst": "정보통신,기계", "acbgCondNmLst": "학력무관", "workRgnNmLst": "대전", "srcUrl": "https://x"}


def test_alio_to_posting():
    p = AlioSource(api_key="k").to_posting(ROW)
    assert p.posting_id == "alio_1" and p.sector == "public"
    assert p.qualification == "정보처리기사 소지자\n경력 3년 이상"
    assert p.preference == "장애인" and p.ncs == ["정보통신", "기계"]


def test_alio_error_hides_key():
    def handler(req):
        return httpx.Response(500, text="boom")
    src = AlioSource(http=httpx.Client(transport=httpx.MockTransport(handler)), api_key="SECRET123", sleep=lambda _: None)
    with pytest.raises(AlioError) as e:
        list(src.fetch(1))
    assert "SECRET123" not in str(e.value)


def test_alio_pages_until_limit():
    calls = []
    def handler(req):
        calls.append(req)
        body = dict(x.split("=") for x in req.content.decode().split("&"))
        assert body["serviceKey"] == "k"          # 키는 POST body
        assert "serviceKey" not in str(req.url)   # URL 에는 없음
        return httpx.Response(200, json={"resultCode": "200", "totalCount": "9",
                                         "result": [{**ROW, "recrutPblntSn": f"{body['pageNo']}-{i}"} for i in range(2)]})
    src = AlioSource(http=httpx.Client(transport=httpx.MockTransport(handler)), api_key="k", sleep=lambda _: None)
    src.cfg = {**src.cfg, "rows_per_page": 2}
    assert len(list(src.fetch(3))) == 3 and len(calls) == 2


def test_manual_split_and_meta(tmp_path):
    f = tmp_path / "p.txt"
    f.write_text("회사: A사\n직무: ML Engineer\n[자격요건]\n- Python\n[우대사항]\n- Docker\n[복지]\n- 식대\n---\n"
                 "그냥 복붙한 공고 https://jobs.example.com/1).\nPyTorch 경험\n", encoding="utf-8")
    src = ManualSource(f)
    raws = list(src.fetch(10))
    a, b = [src.to_posting(r) for r in raws]
    assert (a.org, a.title, a.qualification, a.preference) == ("A사", "ML Engineer", "- Python", "- Docker")
    assert b.org == "" and b.body.startswith("그냥") and b.url == "https://jobs.example.com/1"


def test_split_sections_english():
    q, p = split_sections("Requirements\n- 3+ years Python\nPreferred\n- LLM")
    assert q == "- 3+ years Python" and p == "- LLM"


def test_conversational_headers():
    text = ("[합류하면 하게 될 업무를 소개해 드려요]\n- 모델 서빙\n"
            "[지원 전 확인해 주셔야 할 자격 요건이에요]\n- Python 3년 이상\n1. AI 활용 결과물 (필수 - 가장 중요)\n"
            "[이런 경험이 있으시면 더욱 좋아요]\n- LLM 파인튜닝\n"
            "이런 분들을 찾고 있어요 (지원 자격)\n- PyTorch\n이런 분이면 더 좋아요 (우대 조건)\n- Docker\n"
            "[복지 혜택을 소개해요]\n- 식대")
    q, p = split_sections(text)
    assert q.splitlines() == ["- Python 3년 이상", "1. AI 활용 결과물 (필수 - 가장 중요)", "- PyTorch"]
    assert p.splitlines() == ["- LLM 파인튜닝", "- Docker"]


def test_same_chars_guard():
    from jdskill.collect import same_chars
    assert same_chars("합격축하금: 50만원직무: AI", "합격축하금: 50만원\n직무: AI")
    assert not same_chars("Python 3년", "Python 3 years")
