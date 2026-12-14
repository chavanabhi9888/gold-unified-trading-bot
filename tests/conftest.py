"""Shared test setup."""
import pytest


@pytest.fixture(autouse=True)
def _no_trailing_freeze(request, monkeypatch, tmp_path):
    """Tests see the bots' own rules: the owner's live config/TRAILING_FREEZE.txt is replaced by a missing file,
    except in the test that checks the real file itself (it is marked real_freeze_file)."""
    if request.node.get_closest_marker("real_freeze_file"):
        return
    from gold_unified.demo import freeze
    monkeypatch.setattr(freeze, "FREEZE_FILE", tmp_path / "no_freeze_in_tests.txt")


def pytest_configure(config):
    config.addinivalue_line("markers", "real_freeze_file: read the owner's real config/TRAILING_FREEZE.txt")
