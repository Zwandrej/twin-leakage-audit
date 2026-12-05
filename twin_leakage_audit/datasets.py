# SPDX-License-Identifier: Apache-2.0
"""The datasets the audit runs on: twin-llm's two cohorts first, the genomic extension last."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import data as dat
from .audit import (
    GENOMIC_EXPERIMENTS, GENOMIC_SWEEP, HBA1C_SWEEP, TWIN_LLM_EXPERIMENTS, Experiment, Sweep, run_all, sweep,
)
from .fetch import CACHE_DIR, COHORTS, fetch


@dataclass(frozen=True)
class Dataset:
    key: str
    title: str
    note: str
    experiments: tuple[Experiment, ...]
    sweep: Sweep | None

    def load(self, seed: int = 42, cache_dir: Path = CACHE_DIR) -> pd.DataFrame:
        if self.key in COHORTS:
            return dat.load_cohort(fetch(self.key, cache_dir), cache_dir, self.key)
        return dat.generate_synthetic_twins(n=500, seed=seed)

    def sweep_records(self, records: pd.DataFrame, seed: int = 42) -> pd.DataFrame:
        if self.key in COHORTS:
            return records
        return dat.generate_synthetic_twins(n=5000, seed=seed)

    def source(self) -> dict:
        if self.key in COHORTS:
            c = COHORTS[self.key]
            return {"cohort_id": c.cohort_id, "url": c.url, "sha256": c.sha256}
        return {"generator": "twin_leakage_audit.data.generate_synthetic_twins", "n": 500, "sweep_n": 5000}


DATASETS = {
    d.key: d
    for d in (
        Dataset(
            "twin-llm-10k",
            "twin-llm cohort · 10,000 people",
            "The call's reference twin data: Synthea v4, seed 42, 11,551 records including people who died.",
            TWIN_LLM_EXPERIMENTS,
            HBA1C_SWEEP,
        ),
        Dataset(
            "twin-llm-eval",
            "twin-llm evaluation cohort · 37 people",
            "twin-llm's evaluation cohort. Too small for stable estimates: the quick test run, not a result.",
            TWIN_LLM_EXPERIMENTS,
            None,
        ),
        Dataset(
            "genomic-extension",
            "Extension · synthetic twins with a genomic layer",
            "twin-llm has no genomic data. A synthetic cohort adds one, to test Tier 3 of the framework.",
            GENOMIC_EXPERIMENTS,
            GENOMIC_SWEEP,
        ),
    )
}


def build(key: str, seed: int = 42, thresholds: dict[int, float] | None = None,
          cache_dir: Path = CACHE_DIR) -> tuple[dict, list[Experiment]]:
    """Everything the audit reports for one dataset, as written to results/<key>/."""
    ds = DATASETS[key]
    records = ds.load(seed, cache_dir)
    results, skipped = run_all(records, ds.experiments, seed, thresholds)
    bundle = {
        "dataset": {"key": key, "title": ds.title, "note": ds.note, "n": len(records),
                    "seed": seed, "source": ds.source()},
        "results": results,
    }
    if ds.sweep:
        bundle["sweep"] = sweep(ds.sweep_records(records, seed), ds.sweep, seed, thresholds)
    return bundle, skipped
