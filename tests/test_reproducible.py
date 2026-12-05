# SPDX-License-Identifier: Apache-2.0
"""
The committed results must be what the code produces: python demo.py rebuilds them.

genomic-extension needs nothing. twin-llm-eval downloads 5 MB from twin-llm's
releases; without a network it is skipped, unless REQUIRE_TWIN_LLM=1 (as in CI).
twin-llm-10k runs when its 925 MB archive is already in .twin-llm/ or
TWIN_LLM_10K=1 (the CI job that keeps it cached).
"""

import json
import math
import os
from pathlib import Path

import pytest

from twin_leakage_audit.datasets import build
from twin_leakage_audit.fetch import CACHE_DIR, COHORTS

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"


def _same(a, b, path=""):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            _same(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            _same(x, y, f"{path}[{i}]")
    elif isinstance(a, float) or isinstance(b, float):
        assert math.isclose(a, b, abs_tol=1e-3), f"{path}: {a} != {b}"
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def _check(key: str):
    if not (RESULTS / key / "audit.json").exists():
        pytest.skip(f"no committed results for {key}")
    try:
        bundle, _ = build(key, cache_dir=ROOT / CACHE_DIR)
    except OSError as err:  # no network for the download
        if os.environ.get("REQUIRE_TWIN_LLM"):
            raise
        pytest.skip(f"{key} not available: {err}")
    bundle = json.loads(json.dumps(bundle))
    committed = json.loads((RESULTS / key / "audit.json").read_text())
    _same(committed, {k: bundle[k] for k in ("dataset", "results")})
    if "sweep" in bundle:
        _same(json.loads((RESULTS / key / "sweep.json").read_text()), bundle["sweep"])


def test_genomic_extension_rebuilds():
    _check("genomic-extension")


def test_twin_llm_eval_cohort_rebuilds():
    _check("twin-llm-eval")


@pytest.mark.skipif(
    not (os.environ.get("TWIN_LLM_10K") or (ROOT / CACHE_DIR / "downloads" / COHORTS["twin-llm-10k"].filename).exists()),
    reason="925 MB twin-llm-10k archive not downloaded; set TWIN_LLM_10K=1 to fetch it",
)
def test_twin_llm_10k_rebuilds():
    _check("twin-llm-10k")
