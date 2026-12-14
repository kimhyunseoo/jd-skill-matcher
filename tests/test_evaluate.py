import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("evaluate", Path(__file__).resolve().parents[1] / "eval" / "evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


def test_strict_boundary_counts_as_wrong():
    rows = [{"text": "Python 활용 가능자", "entities": [{"start": 0, "end": 6, "label": "SKILL"}],
             "pred": [{"start": 0, "end": 9, "label": "SKILL"}]}]
    s = ev.score(rows, "pred")
    assert s["micro"]["f1-score"] == 0.0     # 경계가 다르면 오답 (strict)


def test_perfect_and_partial():
    gold = [{"start": 0, "end": 6, "label": "SKILL"}, {"start": 7, "end": 12, "label": "EXP"}]
    rows = [{"text": "Python 3년 이상", "entities": gold, "pred": gold[:1]}]
    s = ev.score(rows, "pred")
    assert s["micro"]["precision"] == 1.0 and s["micro"]["recall"] == 0.5
