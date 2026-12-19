"""Test-suite wiring shared by every test module.

``src/`` is on the path through ``[tool.pytest.ini_options] pythonpath`` in
pyproject.toml. The research scripts under ``ml/`` are not a package and are
imported by a handful of tests (the exchange harness, the freeze audit, the
free-format decoder, the offset probe, the SBR arm), so their directory is put
on the path here, once, instead of in each of those files.
"""

import sys
from pathlib import Path

_ML = Path(__file__).resolve().parent.parent / "ml"
if str(_ML) not in sys.path:
    sys.path.insert(0, str(_ML))

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_result_cache(monkeypatch, tmp_path_factory):
    """No test reads or writes the user's result cache.

    A scan through ``run_analysis_loop`` would otherwise answer a file from a
    previous test run (or from the developer's own scans) instead of analysing
    it. Tests of the cache build a ``ResultCache`` on a path of their own.
    """
    monkeypatch.setenv("FLAC_DETECTIVE_NO_CACHE", "1")
    monkeypatch.setenv("FLAC_DETECTIVE_CACHE_DIR", str(tmp_path_factory.mktemp("cache")))
