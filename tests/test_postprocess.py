from jdskill.ner.postprocess import clean


def sp(text, frag, label):
    i = text.index(frag)
    return {"start": i, "end": i + len(frag), "label": label}


def test_cleaning_rules():
    t = "TOEFL 550점(PBT), G-TELP Level2의 64점, 운전면허증 소지, 유기계약직(경력), 기술 6급, 경력 3년 이상"
    got = clean(t, [sp(t, "TOEFL 550점(PBT)", "CERT"), sp(t, "G-TELP Level2의", "CERT"), sp(t, "운전면허증", "CERT"),
                    sp(t, "직", "EXP"), sp(t, "6급", "EXP"), sp(t, "경력 3년 이상", "EXP")])
    assert [g["text"] for g in got] == ["TOEFL 550점", "G-TELP Level2", "운전면허", "경력 3년 이상"]


def test_keeps_korean_names():
    t = "정보처리기사 및 정보보안기사"
    got = clean(t, [sp(t, "정보처리기사", "CERT"), sp(t, "정보보안기사", "CERT")])
    assert [g["text"] for g in got] == ["정보처리기사", "정보보안기사"]
