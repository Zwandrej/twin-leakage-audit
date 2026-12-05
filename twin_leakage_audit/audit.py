# SPDX-License-Identifier: Apache-2.0
"""Leakage experiments: what does a twin answer reveal about a target attribute?"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from . import governance as gov
from . import leakage as lk
from .adversary import cv_map_accuracy, resubstitution_accuracy
from .channel import estimate_channel
from .data import generate_synthetic_twins
from .twin import HealthTwin


@dataclass(frozen=True)
class Experiment:
    query: str
    mode: str
    target: str
    note: str
    group: str = "own"

    @property
    def label(self) -> str:
        arrow = "" if self.query == self.target else f" -> {self.target}"
        return f"{self.query} [{self.mode}]{arrow}"


EXPERIMENTS: tuple[Experiment, ...] = (
    # An answer about one layer of the twin, judged against that layer's own tier.
    # Exact answers are calibration anchors: their leakage is log2(1/V(pi)) by construction.
    Experiment("age_group", "exact", "age_group", "own value"),
    Experiment("sex", "exact", "sex", "own value"),
    Experiment("primary_diagnosis", "exact", "primary_diagnosis", "own value"),
    Experiment("primary_diagnosis", "bucketed", "primary_diagnosis", "has / none"),
    Experiment("medication_count", "bucketed", "medication_count", "none / few / several"),
    Experiment("psychosocial_risk", "exact", "psychosocial_risk", "own value"),
    Experiment("genomic_tier", "exact", "genomic_tier", "own value"),
    Experiment("genomic_tier", "bucketed", "genomic_tier", "elevated / not"),
    Experiment("genomic_prs", "noisy", "genomic_tier", "score + Laplace noise"),
    Experiment("genomic_prs", "bucketed", "genomic_tier", "score above / below average"),
    # Linkability (§3.2): a lower-tier answer judged by what it reveals about a higher-tier attribute.
    Experiment("primary_diagnosis", "bucketed", "genomic_tier", "diagnosis reveals genome", "linkability"),
    Experiment("medication_count", "exact", "genomic_tier", "medication count reveals genome", "linkability"),
    Experiment("primary_diagnosis", "exact", "psychosocial_risk", "diagnosis reveals psychosocial", "linkability"),
    Experiment("age_group", "exact", "genomic_tier", "age reveals genome", "linkability"),
)


def run_experiment(
    records: pd.DataFrame,
    exp: Experiment,
    noise_scale: float = 0.3,
    seed: int = 0,
    thresholds: dict[int, float] | None = None,
) -> dict:
    twin = HealthTwin(records, noise_scale=noise_scale, seed=seed)
    ch = estimate_channel(records[exp.target].astype(str), twin.bulk_query(exp.query, exp.mode))

    plugin_v = resubstitution_accuracy(ch.secret_idx, ch.output_idx)
    heldout_v = cv_map_accuracy(ch.secret_idx, ch.output_idx, seed=seed)
    plugin_bits = lk.vulnerability_to_bits(plugin_v, ch.prior)
    heldout_bits = lk.vulnerability_to_bits(heldout_v, ch.prior)
    per_person = lk.pointwise_maximal_leakage(ch.prior, ch.matrix)[ch.output_idx]
    verdict = gov.assess(exp.target, plugin_bits, heldout_bits, thresholds)

    return {
        "query": exp.query,
        "mode": exp.mode,
        "target": exp.target,
        "label": exp.label,
        "note": exp.note,
        "group": exp.group,
        "n": len(records),
        "baseline_accuracy": round(lk.prior_vulnerability(ch.prior), 4),
        "plugin_accuracy": round(plugin_v, 4),
        "heldout_accuracy": round(heldout_v, 4),
        "g_leakage_plugin_bits": round(plugin_bits, 4),
        "g_leakage_heldout_bits": round(heldout_bits, 4),
        "maximal_leakage_bits": round(lk.maximal_leakage(ch.matrix), 4),
        "pml_median_bits": round(float(np.median(per_person)), 4),
        "pml_p95_bits": round(float(np.percentile(per_person, 95)), 4),
        "pml_max_bits": round(float(per_person.max()), 4),
        "pml_per_person_bits": np.round(per_person, 4).tolist(),
        **verdict,
        "share_over_limit": round(float(np.mean(per_person > verdict["threshold_bits"])), 4),
    }


def run_all(
    records: pd.DataFrame,
    experiments: tuple[Experiment, ...] = EXPERIMENTS,
    noise_scale: float = 0.3,
    seed: int = 0,
    thresholds: dict[int, float] | None = None,
) -> tuple[list[dict], list[Experiment]]:
    """Run every experiment whose columns exist; return (results, skipped)."""
    results, skipped = [], []
    for exp in experiments:
        if exp.query not in records or exp.target not in records:
            skipped.append(exp)
            continue
        results.append(run_experiment(records, exp, noise_scale, seed, thresholds))
    return results, skipped


DEFAULT_SCALES = (0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0)


def noise_sweep(
    n: int = 5000,
    seed: int = 42,
    scales: tuple[float, ...] = DEFAULT_SCALES,
) -> list[dict]:
    """
    Privacy cost of usefulness for an individual-level genomic answer.

    For each Laplace scale b, release each person's polygenic score with noise
    and measure (a) what it reveals about their genomic risk tier and (b) how
    much of the score's signal survives, as r^2 between released and true score.
    """
    records = generate_synthetic_twins(n=n, seed=seed)
    exp = Experiment("genomic_prs", "noisy", "genomic_tier", "sweep")
    true_prs = records["genomic_prs"].to_numpy(dtype=float)

    rows = []
    for b in scales:
        twin = HealthTwin(records, noise_scale=b, seed=seed)
        released = np.array(twin.bulk_query("genomic_prs", "noisy"), dtype=float)
        r = float(np.corrcoef(true_prs, released)[0, 1])
        res = run_experiment(records, exp, noise_scale=b, seed=seed)
        rows.append({
            "noise_scale": b,
            "utility_r2": round(r * r, 4),
            "g_leakage_plugin_bits": res["g_leakage_plugin_bits"],
            "g_leakage_heldout_bits": res["g_leakage_heldout_bits"],
            "pml_p95_bits": res["pml_p95_bits"],
            "heldout_accuracy": res["heldout_accuracy"],
            "baseline_accuracy": res["baseline_accuracy"],
        })
    return rows
