from datetime import date

from jdmatch import db
from jdmatch.loaders import load_experiences
from jdmatch.schemas import ExperienceUnit, JobPosting, UnitKind
from jdmatch.sources.local import LocalSource


def test_example_experiences_load(cfg):
    profile, exps = load_experiences(cfg)
    assert profile.target_role == "AI Engineer" and profile.years == 0
    assert {e.id for e in exps} >= {"industry-rag", "capstone-lstm"}


def test_db_roundtrip_with_embedding(cfg):
    conn = db.connect(cfg["paths"]["db"])
    p = JobPosting(id="p1", company="A", title="t", source="sample", collected_at=date(2026, 12, 11))
    u = ExperienceUnit(id="e#u1", experience_id="e", kind=UnitKind.tech, text="Docker", embedding=[0.5, -1.0, 2.0])
    db.save(conn, "postings", [p])
    db.save(conn, "units", [u])
    assert db.load(conn, "postings") == [p]
    assert db.load(conn, "units")[0].embedding == [0.5, -1.0, 2.0]
    db.save(conn, "postings", [], replace_all=True)
    assert db.load(conn, "postings") == []


def test_local_sample_source(cfg):
    ps = LocalSource(cfg, sample=True).fetch("AI Engineer", 10)
    assert ps and ps[0].id == "p00_sample" and "[자격요건]" in ps[0].raw_text
    assert ps[0].company == "회사A"
