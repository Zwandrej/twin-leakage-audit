# SPDX-License-Identifier: Apache-2.0
"""The committed results must be what the code produces: python demo.py rebuilds them."""

import json
import math
from pathlib import Path

import pytest

from twin_leakage_audit.audit import noise_sweep, run_all
from twin_leakage_audit.data import generate_synthetic_twins

RESULTS = Path(__file__).resolve().parent.parent / "results"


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


@pytest.mark.skipif(not (RESULTS / "audit.json").exists(), reason="no committed results")
def test_committed_results_rebuild():
    audit, _ = run_all(generate_synthetic_twins(n=500, seed=42), noise_scale=0.3, seed=42)
    _same(json.loads((RESULTS / "audit.json").read_text()), json.loads(json.dumps(audit)))
    _same(json.loads((RESULTS / "sweep.json").read_text()), json.loads(json.dumps(noise_sweep(seed=42))))
