# SPDX-License-Identifier: Apache-2.0
"""Leakage experiments: what does a twin answer reveal about a target attribute?"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from . import governance as gov
from . import leakage as lk
from .adversary import cv_map_accuracy, resubstitution_accuracy
from .channel import estimate_channel
from .twin import HealthTwin


@dataclass(frozen=True)
class Experiment:
    query: str
    mode: str
    target: str
    note: str
    group: str = "own"
    noise: float | None = None  # Laplace scale b in the query attribute's units

    @property
    def label(self) -> str:
        arrow = "" if self.query == self.target else f" -> {self.target}"
        return f"{self.query} [{self.mode}]{arrow}"


# The main audit: answers a twin-llm twin can give from its Synthea FHIR record.
# Exact answers about the target itself are calibration anchors: their leakage
# is log2(1/V(pi)) by construction.
TWIN_LLM_EXPERIMENTS: tuple[Experiment, ...] = (
    Experiment("age_group", "exact", "age_group", "own value"),
    Experiment("sex", "exact", "sex", "own value"),
    Experiment("postal_area", "exact", "postal_area", "first three digits"),
    Experiment("primary_diagnosis", "exact", "primary_diagnosis", "own value"),
    Experiment("primary_diagnosis", "bucketed", "primary_diagnosis", "has / none"),
    Experiment("diabetes_status", "exact", "diabetes_status", "own value"),
    Experiment("medication_count", "bucketed", "medication_count", "none / few / several"),
    Experiment("psychosocial_risk", "exact", "psychosocial_risk", "own value"),
    # Linkability (§3.2): an answer about one thing, judged by what it reveals about another.
    Experiment("hba1c", "exact", "diabetes_status", "latest HbA1c", "linkability"),
    Experiment("hba1c", "noisy", "diabetes_status", "HbA1c + Laplace noise, b = 1 %", "linkability", 1.0),
    Experiment("hba1c", "bucketed", "diabetes_status", "HbA1c in ADA bands", "linkability"),
    Experiment("hba1c", "recorded", "diabetes_status", "only whether an HbA1c exists", "linkability"),
    Experiment("medication_count", "exact", "primary_diagnosis", "number of medicines", "linkability"),
    Experiment("bmi", "bucketed", "primary_diagnosis", "BMI in WHO bands", "linkability"),
    Experiment("systolic_bp", "bucketed", "primary_diagnosis", "blood pressure band", "linkability"),
    Experiment("age_group", "exact", "diabetes_status", "age reveals diagnosis", "linkability"),
    Experiment("primary_diagnosis", "exact", "psychosocial_risk", "diagnosis reveals psychosocial", "linkability"),
)

# The extension: a synthetic twin with a genomic layer, which twin-llm does not have.
GENOMIC_EXPERIMENTS: tuple[Experiment, ...] = (
    Experiment("age_group", "exact", "age_group", "own value"),
    Experiment("sex", "exact", "sex", "own value"),
    Experiment("primary_diagnosis", "exact", "primary_diagnosis", "own value"),
    Experiment("primary_diagnosis", "bucketed", "primary_diagnosis", "has / none"),
    Experiment("medication_count", "bucketed", "medication_count", "none / few / several"),
    Experiment("psychosocial_risk", "exact", "psychosocial_risk", "own value"),
    Experiment("genomic_tier", "exact", "genomic_tier", "own value"),
    Experiment("genomic_tier", "bucketed", "genomic_tier", "elevated / not"),
    Experiment("genomic_prs", "noisy", "genomic_tier", "score + Laplace noise, b = 0.3", noise=0.3),
    Experiment("genomic_prs", "bucketed", "genomic_tier", "score above / below average"),
    Experiment("primary_diagnosis", "bucketed", "genomic_tier", "diagnosis reveals genome", "linkability"),
    Experiment("medication_count", "exact", "genomic_tier", "medication count reveals genome", "linkability"),
    Experiment("primary_diagnosis", "exact", "psychosocial_risk", "diagnosis reveals psychosocial", "linkability"),
    Experiment("age_group", "exact", "genomic_tier", "age reveals genome", "linkability"),
)
EXPERIMENTS = TWIN_LLM_EXPERIMENTS + GENOMIC_EXPERIMENTS


def run_experiment(
    records: pd.DataFrame,
    exp: Experiment,
    seed: int = 0,
    thresholds: dict[int, float] | None = None,
    noise_scale: float | None = None,
) -> dict:
    b = noise_scale if noise_scale is not None else (exp.noise if exp.noise is not None else 0.0)
    twin = HealthTwin(records, noise_scale=b, seed=seed)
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
        "pml_distribution": distribution(per_person),
        **verdict,
        "share_over_limit": round(float(np.mean(per_person > verdict["threshold_bits"])), 4),
    }


def distribution(per_person: np.ndarray) -> list[list]:
    """Per-person leakage as [bits, people] pairs, most exposed first.

    A person's PML depends only on the answer they received, so an experiment
    has at most as many distinct values as it has answers.
    """
    values, counts = np.unique(np.round(per_person, 4), return_counts=True)
    return [[float(v), int(c)] for v, c in zip(values[::-1], counts[::-1])]


def run_all(
    records: pd.DataFrame,
    experiments: tuple[Experiment, ...] = TWIN_LLM_EXPERIMENTS,
    seed: int = 0,
    thresholds: dict[int, float] | None = None,
) -> tuple[list[dict], list[Experiment]]:
    """Run every experiment whose columns exist; return (results, skipped)."""
    results, skipped = [], []
    for exp in experiments:
        if exp.query not in records or exp.target not in records:
            skipped.append(exp)
            continue
        results.append(run_experiment(records, exp, seed, thresholds))
    return results, skipped


# ---------------------------------------------------------------------------
# The deciding experiment: how much noise does an individual-level answer need?
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Sweep:
    query: str
    target: str
    title: str
    answer: str
    unit: str
    scales: tuple[float, ...]
    default_noise: float


HBA1C_SWEEP = Sweep(
    "hba1c", "diabetes_status",
    "Noise hides the HbA1c value, not that there is one",
    "latest HbA1c", "%",
    (0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0),
    1.0,
)
GENOMIC_SWEEP = Sweep(
    "genomic_prs", "genomic_tier",
    "Making one person's genomic answer safe removes almost all of its signal",
    "polygenic score", "SD",
    (0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 8.0),
    0.3,
)


def sweep(records: pd.DataFrame, spec: Sweep, seed: int = 42,
          thresholds: dict[int, float] | None = None) -> dict:
    """
    For each Laplace scale b, release each person's value with noise and measure
    what the answer reveals about the target: on average (held-out g-leakage)
    and per person (pointwise maximal leakage). Utility is r² between released
    and true value over the people who have one. The floor is what the answer
    reveals when only its existence is released, which no noise removes.
    """
    exp = Experiment(spec.query, "noisy", spec.target, "sweep")
    has = records[spec.query].notna().to_numpy()
    true = records[spec.query].to_numpy(dtype=float)[has]
    rows = []
    for b in spec.scales:
        released = HealthTwin(records, noise_scale=b, seed=seed).bulk_query(spec.query, "noisy")
        values = np.array([float(v) for v, h in zip(released, has) if h])
        r = float(np.corrcoef(true, values)[0, 1]) if b or len(values) < 2 else 1.0
        res = run_experiment(records, exp, seed, thresholds, noise_scale=b)
        rows.append({
            "noise_scale": b,
            "utility_r2": round(r * r, 4),
            **{k: res[k] for k in ("g_leakage_plugin_bits", "g_leakage_heldout_bits", "pml_p95_bits",
                                   "share_over_limit", "heldout_accuracy", "baseline_accuracy",
                                   "pml_distribution")},
        })
    floor = None
    if not has.all():
        res = run_experiment(records, Experiment(spec.query, "recorded", spec.target, "floor"), seed, thresholds)
        floor = {k: res[k] for k in ("g_leakage_plugin_bits", "g_leakage_heldout_bits", "pml_p95_bits",
                                     "share_over_limit", "heldout_accuracy", "baseline_accuracy",
                                     "pml_distribution")}
    tier = gov.get_tier(spec.target)
    limit = (thresholds or {}).get(tier.tier, tier.threshold_bits)
    return {
        "spec": asdict(spec), "n": len(records), "n_with_value": int(has.sum()),
        "target_tier": tier.tier, "threshold_bits": limit, "rows": rows, "floor": floor,
    }
