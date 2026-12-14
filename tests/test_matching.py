from jdskill.matching import Profile, exp_years, frequency, norm, posting_readiness


def test_norm_synonyms():
    assert norm("파이썬") == norm("Python") == "python"
    assert norm("K8s") == "kubernetes"
    assert norm("TOEIC 700점", "CERT") == "toeic"


def test_exp_and_cert_score():
    p = Profile(years=3, skills=["Python"], certs=["TOEIC 850점", "정보처리기사"])
    assert p.has("경력 3년 이상", "EXP") and not p.has("5년 이상", "EXP") and p.has("신입", "EXP")
    assert p.has("TOEIC 700점", "CERT") and not p.has("TOEIC 900점", "CERT")
    assert p.has("정처기", "CERT") and not p.has("SQLD", "CERT")
    assert exp_years("6개월 이상") == 0.5


def test_or_group_and_frequency():
    post = {"entities": [{"text": "Python", "label": "SKILL", "sent_id": "a"}, {"text": "Java", "label": "SKILL", "sent_id": "a"},
                         {"text": "Docker", "label": "SKILL", "sent_id": "b"}]}
    sents = {"a": "Python 또는 Java 개발 가능자", "b": "Docker 경험"}
    r = posting_readiness(post, Profile(skills=["python"]), sents)
    assert (r["met"], r["total"], r["missing"]) == (1, 2, ["Docker"])
    f = frequency([post, post], Profile(skills=["python"]))
    assert f[0]["공고 수"] == 2 and {x["역량"]: x["충족"] for x in f}["Docker"] is False


def test_weighted_frequency_required_beats_preferred():
    # LLM: 우대로만 3개 공고(1.5점) · Python: 필수로 2개 공고(2점) → Python 이 위
    mk = lambda t, sid: {"text": t, "label": "SKILL", "sent_id": sid}
    posts = [{"entities": [mk("LLM", "p"), mk("Python", "q")]}, {"entities": [mk("LLM", "p"), mk("Python", "q")]},
             {"entities": [mk("LLM", "p")]}]
    f = frequency(posts, Profile(), {"p": "pref", "q": "qual"})
    assert [r["역량"] for r in f] == ["Python", "LLM"]
    assert (f[1]["필수"], f[1]["우대"], f[1]["점수"], f[1]["공고 수"]) == (0, 3, 1.5, 3)
    # 같은 공고에서 필수·우대 둘 다 나오면 필수로 한 번만
    both = frequency([{"entities": [mk("Docker", "q"), mk("Docker", "p")]}], Profile(), {"p": "pref", "q": "qual"})
    assert (both[0]["필수"], both[0]["우대"]) == (1, 0)


def test_guess_fields_and_roadmap():
    from jdskill.matching import guess_fields, roadmap
    lines = ["[자격요건]", "Python 경험", "Docker 경험", "[우대사항]", "LangGraph 경험", "정보처리기사 소지자 우대"]
    assert guess_fields(lines) == ["qual", "qual", "qual", "pref", "pref", "pref"]
    assert guess_fields(["Kubernetes 경험자 우대", "Python 필수"]) == ["pref", "qual"]
    ents = [{"text": "Python", "label": "SKILL", "sent_id": "1"}, {"text": "Docker", "label": "SKILL", "sent_id": "2"},
            {"text": "LangGraph", "label": "SKILL", "sent_id": "4"}]
    sf = {str(i): f for i, f in enumerate(guess_fields(lines))}
    st_ = {str(i): l for i, l in enumerate(lines)}
    r = posting_readiness({"entities": ents}, Profile(skills=["Python"]), st_, sf)
    assert (r["qual"]["met"], r["qual"]["total"], r["pref"]["met"], r["pref"]["total"]) == (1, 2, 0, 1)
    market = [{"역량": "LangGraph", "라벨": "SKILL", "공고 수": 6, "점수": 4.0},
              {"역량": "Docker", "라벨": "SKILL", "공고 수": 9, "점수": 7.0}]
    steps = roadmap(r, market)
    assert [s["단계"] for s in steps] == ["1단계 · 필수", "2단계 · 우대"]
    assert steps[0]["할 일"][0]["역량"] == "Docker" and steps[0]["할 일"][0]["다른 공고"] == 9
    assert steps[1]["할 일"][0]["역량"] == "LangGraph"
