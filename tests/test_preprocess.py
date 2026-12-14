from jdskill.preprocess import SOCIAL, classify, split_lines, split_of

CFG = {"test_pct_public": 5, "test_pct_private": 50, "val_pct": 10}


def test_bullets_and_sentence_split():
    assert split_lines("□ 정보처리기사 소지자\n  1) Python 가능자임. 경력 3년 이상") == ["정보처리기사 소지자", "Python 가능자임", "경력 3년 이상"]


def test_noise_rules():
    assert classify("남자의 경우 병역필 또는 면제자") == "military"
    assert classify("우리 공사 인사규정에 의한 결격사유가 없는 자") == "disqualify"
    assert classify("연령, 성별, 학력 제한 없음") == "no_limit"
    assert classify("주민등록상 주소지가 광주/전남지역인 자") == "residence"
    assert classify("공통 지원자격") == "header"
    assert classify("[공통]") in {"header", "too_short"}
    assert classify("정보처리기사 자격증 소지자") is None
    assert classify("관련 분야 경력 3년 이상인 자") is None
    assert classify("TOEIC 700점 이상") is None


def test_social_tag():
    assert SOCIAL.search("취업지원대상자, 장애인 우대")
    assert not SOCIAL.search("정보보안 관련 자격증 우대")


def test_split_is_stable_and_sector_aware():
    assert split_of("alio_1", "public", CFG) == split_of("alio_1", "public", CFG)
    priv = [split_of(f"private_{i:03d}", "private", CFG) for i in range(200)]
    pub = [split_of(f"alio_{i}", "public", CFG) for i in range(2000)]
    assert 0.35 < priv.count("test") / 200 < 0.65
    assert 0.02 < pub.count("test") / 2000 < 0.08
