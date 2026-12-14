import copy

import pytest

from jdmatch.config import load_config


@pytest.fixture
def cfg(tmp_path):
    c = copy.deepcopy(load_config())
    c["paths"]["cache_dir"] = str(tmp_path / "cache")
    c["paths"]["db"] = str(tmp_path / "app.db")
    return c
