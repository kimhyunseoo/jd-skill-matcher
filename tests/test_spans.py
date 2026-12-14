from jdskill.labeling.spans import LABELS, bio_labels, bio_to_spans, locate


def test_locate_exact_and_repeat():
    t = "Python 또는 Java, Python 3년 이상"
    spans, dropped = locate(t, [{"text": "Python", "label": "SKILL"}, {"text": "Java", "label": "SKILL"},
                                {"text": "Python", "label": "SKILL"}, {"text": "3년 이상", "label": "EXP"}])
    assert [(s["start"], s["text"]) for s in spans] == [(0, "Python"), (10, "Java"), (16, "Python"), (23, "3년 이상")]
    assert dropped == []


def test_locate_drops_hallucination_and_overlap():
    spans, dropped = locate("정보처리기사 소지자", [{"text": "SQLD", "label": "CERT"},
                                                  {"text": "정보처리기사", "label": "CERT"},
                                                  {"text": "정보처리", "label": "SKILL"}])
    assert [s["text"] for s in spans] == ["정보처리기사"]
    assert {d["reason"] for d in dropped} == {"not_found", "overlap"}


def test_bio_alignment_subwords():
    # "PyTorch 경험" 을 Py / Tor / ch / 경험 으로 쪼갰다고 가정 + [CLS],[SEP]
    offsets = [(0, 0), (0, 2), (2, 5), (5, 7), (8, 10), (0, 0)]
    ids = bio_labels(offsets, [{"start": 0, "end": 7, "label": "SKILL"}])
    assert [LABELS[i] if i >= 0 else -100 for i in ids] == [-100, "B-SKILL", "I-SKILL", "I-SKILL", "O", -100]
    assert bio_to_spans(offsets, ["O", "B-SKILL", "I-SKILL", "I-SKILL", "O", "O"]) == [{"start": 0, "end": 7, "label": "SKILL"}]


def test_gold_render_parse_roundtrip():
    from jdskill.labeling.gold import parse, render
    text = "Python 또는 Java 개발 3년 이상"
    spans = [{"start": 0, "end": 6, "label": "SKILL"}, {"start": 10, "end": 14, "label": "SKILL"},
             {"start": 18, "end": 23, "label": "EXP"}]
    marked = render(text, spans)
    assert marked == "[Python|SKILL] 또는 [Java|SKILL] 개발 [3년 이상|EXP]"
    t2, s2 = parse(marked)
    assert t2 == text and [(s["start"], s["end"], s["label"]) for s in s2] == [(s["start"], s["end"], s["label"]) for s in spans]
