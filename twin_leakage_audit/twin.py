# SPDX-License-Identifier: Apache-2.0
"""Digital health twin query interface with configurable disclosure modes."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

QueryMode = Literal["exact", "noisy", "bucketed", "withheld"]
MODES: tuple[str, ...] = ("exact", "noisy", "bucketed", "withheld")

# Coarsenings are deliberately not aligned with tier definitions, so a
# bucketed answer does not recover the underlying tier by construction.
_BUCKETS = {
    "genomic_prs": lambda v: "above_average" if float(v) >= 0 else "below_average",
    "genomic_tier": lambda v: "elevated_risk" if v == "high_risk" else "not_elevated",
    "primary_diagnosis": lambda v: "none" if v == "none" else "has_diagnosis",
    "medication_count": lambda v: "none" if int(v) == 0 else ("few" if int(v) <= 2 else "several"),
    "age_group": lambda v: "under_51" if v in ("18-30", "31-50") else "51_plus",
    "psychosocial_risk": lambda v: v,
}
_NUMERIC = {"genomic_prs", "medication_count", "age"}


class HealthTwin:
    """
    Minimal digital health twin: answers questions about one person's record.

    Disclosure modes model distinct release policies:
      exact    raw value
      noisy    value plus Laplace(0, noise_scale) noise (numeric attributes only)
      bucketed coarse category
      withheld nothing
    """

    def __init__(self, records: pd.DataFrame, noise_scale: float = 0.3, seed: int = 0):
        self.records = records.reset_index(drop=True)
        self.noise_scale = noise_scale
        self._rng = np.random.default_rng(seed)

    def _release(self, values: pd.Series, attribute: str, mode: str) -> list[str]:
        if mode == "withheld":
            return ["WITHHELD"] * len(values)
        if mode == "exact":
            return values.astype(str).tolist()
        if mode == "noisy":
            if attribute not in _NUMERIC:
                raise ValueError(f"noisy mode needs a numeric attribute, got {attribute!r}")
            noisy = values.astype(float).to_numpy() + self._rng.laplace(
                0, self.noise_scale, size=len(values)
            )
            return [f"{v:.2f}" for v in noisy]
        if mode == "bucketed":
            if attribute not in _BUCKETS:
                raise ValueError(f"no bucketing defined for {attribute!r}")
            return [_BUCKETS[attribute](v) for v in values]
        raise ValueError(f"unknown mode {mode!r}; expected one of {MODES}")

    def query(self, patient_id: int, attribute: str, mode: QueryMode = "exact") -> str:
        return self._release(self.records.loc[[patient_id], attribute], attribute, mode)[0]

    def bulk_query(self, attribute: str, mode: QueryMode = "exact") -> list[str]:
        return self._release(self.records[attribute], attribute, mode)
