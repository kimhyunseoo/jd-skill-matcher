import copy

from jdmatch import pipeline
from jdmatch.config import load_config


def test_fetch_sample_then_extract_stops_at_user_todo(tmp_path, monkeypatch, capsys):
    cfg = copy.deepcopy(load_config())
    cfg["paths"]["db"] = str(tmp_path / "app.db")
    cfg["paths"]["cache_dir"] = str(tmp_path / "cache")
    monkeypatch.setattr(pipeline, "load_config", lambda: cfg)
    monkeypatch.setattr(pipeline, "_client", lambda c: object())

    assert pipeline.main(["fetch", "--source", "sample"]) == 0
    assert pipeline.main(["run", "--source", "sample", "--until", "extract"]) == 2
    err = capsys.readouterr().err
    assert "extract_posting" in err


def test_missing_key_is_friendly(tmp_path, monkeypatch, capsys):
    cfg = copy.deepcopy(load_config())
    cfg["paths"]["db"] = str(tmp_path / "app.db")
    monkeypatch.setattr(pipeline, "load_config", lambda: cfg)
    monkeypatch.delenv("NIM_API_KEY", raising=False)
    monkeypatch.setenv("JDM_LLM_BACKEND", "nim")
    monkeypatch.setattr("jdmatch.config.load_dotenv", lambda *a, **k: None)
    assert pipeline.main(["run", "--source", "sample", "--until", "extract"]) == 3
    assert "NIM_API_KEY" in capsys.readouterr().err
