# SPDX-License-Identifier: Apache-2.0
"""Digital health twin query interface with configurable disclosure modes."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

QueryMode = Literal["exact", "noisy", "bucketed", "recorded", "withheld"]
MODES: tuple[str, ...] = ("exact", "noisy", "bucketed", "recorded", "withheld")
NO_RECORD = "no record"


def _bands(edges: list[float], labels: list[str]):
    def band(v) -> str:
        return labels[int(np.searchsorted(edges, float(v), side="right"))]
    return band


# Coarsenings follow common clinical cut-offs where there is one; they are not
# aligned with the governance tiers, so a bucketed answer does not recover a
# tier by construction.
_BUCKETS = {
    # twin-llm attributes
    "primary_diagnosis": lambda v: "none" if v == "none" else "has_diagnosis",
    "medication_count": lambda v: "none" if int(v) == 0 else ("few" if int(v) <= 2 else "several"),
    "age_group": lambda v: "under_31" if v in ("0-17", "18-30") else "31_plus",
    "psychosocial_risk": lambda v: v,
    "hba1c": _bands([5.7, 6.5], ["below_5.7", "5.7_to_6.4", "6.5_plus"]),  # ADA bands, %
    "bmi": _bands([18.5, 25, 30], ["under_18.5", "18.5_to_25", "25_to_30", "30_plus"]),  # WHO, kg/m2
    "systolic_bp": _bands([120, 140], ["under_120", "120_to_139", "140_plus"]),  # mmHg
    "phq2": _bands([3], ["screen_negative", "screen_positive"]),  # PHQ-2 cut-off 3
    # genomic extension (synthetic generator)
    "genomic_prs": lambda v: "above_average" if float(v) >= 0 else "below_average",
    "genomic_tier": lambda v: "elevated_risk" if v == "high_risk" else "not_elevated",
}
_NUMERIC = {"age", "medication_count", "hba1c", "bmi", "systolic_bp", "phq2", "genomic_prs"}


class HealthTwin:
    """
    Minimal digital health twin: answers questions about one person's record.

    Disclosure modes model distinct release policies:
      exact     the recorded value
      noisy     value plus Laplace(0, noise_scale) noise, in the attribute's units
      bucketed  coarse category
      recorded  only whether the record holds a value
      withheld  nothing
    A missing value is answered as "no record" in every mode but withheld:
    a twin that answers truthfully cannot hide that it has nothing to say.
    """

    def __init__(self, records: pd.DataFrame, noise_scale: float = 0.3, seed: int = 0):
        self.records = records.reset_index(drop=True)
        self.noise_scale = noise_scale
        self._rng = np.random.default_rng(seed)

    def _release(self, values: pd.Series, attribute: str, mode: str) -> list[str]:
        if mode == "withheld":
            return ["WITHHELD"] * len(values)
        missing = values.isna().to_numpy()
        if mode == "recorded":
            return [NO_RECORD if m else "recorded" for m in missing]
        if mode == "exact":
            out = [_fmt(v) for v in values]
        elif mode == "noisy":
            if attribute not in _NUMERIC:
                raise ValueError(f"noisy mode needs a numeric attribute, got {attribute!r}")
            noise = self._rng.laplace(0, self.noise_scale, size=len(values))
            out = [f"{v:.2f}" for v in values.astype(float).to_numpy() + noise]
        elif mode == "bucketed":
            if attribute not in _BUCKETS:
                raise ValueError(f"no bucketing defined for {attribute!r}")
            out = [None if m else _BUCKETS[attribute](v) for v, m in zip(values, missing)]
        else:
            raise ValueError(f"unknown mode {mode!r}; expected one of {MODES}")
        return [NO_RECORD if m else o for o, m in zip(out, missing)]

    def query(self, patient_id: int, attribute: str, mode: QueryMode = "exact") -> str:
        return self._release(self.records.loc[[patient_id], attribute], attribute, mode)[0]

    def bulk_query(self, attribute: str, mode: QueryMode = "exact") -> list[str]:
        return self._release(self.records[attribute], attribute, mode)


def _fmt(v) -> str:
    if isinstance(v, (float, np.floating)) and float(v).is_integer():
        return str(int(v))
    return str(v)
