from train.make_dataset import gold_posting_ids


def test_gold_ids_skip_template(tmp_path):
    (tmp_path / "_template.yaml").write_text("posting_id: p00_sample\n", encoding="utf-8")
    (tmp_path / "p01.yaml").write_text("posting_id: saramin_1\n", encoding="utf-8")
    (tmp_path / "p02.yaml").write_text("requirements: []\n", encoding="utf-8")
    assert gold_posting_ids(tmp_path) == {"saramin_1", "p02"}
