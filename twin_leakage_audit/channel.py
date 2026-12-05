# SPDX-License-Identifier: Apache-2.0
"""Empirical channel estimation from (secret, twin answer) pairs."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

MAX_CATEGORICAL_LEVELS = 20


@dataclass(frozen=True)
class Channel:
    """C[x, y] = P(answer = y | secret = x), plus each person's indices into it."""

    matrix: np.ndarray
    prior: np.ndarray
    secret_labels: list[str]
    output_labels: list[str]
    secret_idx: np.ndarray
    output_idx: np.ndarray


def _is_numeric(values: Sequence[str]) -> bool:
    try:
        for v in values:
            float(v)
    except ValueError:
        return False
    return True


def discretize(values: Sequence[str], n_bins: int) -> list[str]:
    """Bin numeric answers into quantile buckets (label-free, so no target leakage)."""
    floats = np.array([float(v) for v in values])
    edges = np.unique(np.quantile(floats, np.linspace(0, 1, n_bins + 1)))
    if len(edges) < 2:
        return ["q0"] * len(floats)
    binned = pd.cut(floats, bins=edges, labels=False, include_lowest=True)
    return [f"q{int(b)}" for b in binned]


def estimate_channel(secrets: Sequence[str], outputs: Sequence[str]) -> Channel:
    """
    Estimate the channel from one (secret, answer) pair per person.

    High-cardinality numeric answers (e.g. noisy scores) are binned into
    quantiles, with fewer bins for small cohorts so cells keep enough mass.
    """
    secrets = [str(s) for s in secrets]
    outputs = [str(o) for o in outputs]
    if len(set(outputs)) > MAX_CATEGORICAL_LEVELS and _is_numeric(outputs):
        outputs = discretize(outputs, n_bins=max(2, min(10, len(outputs) // 50)))

    secret_labels = sorted(set(secrets))
    output_labels = sorted(set(outputs))
    s_pos = {s: i for i, s in enumerate(secret_labels)}
    o_pos = {o: j for j, o in enumerate(output_labels)}
    secret_idx = np.array([s_pos[s] for s in secrets])
    output_idx = np.array([o_pos[o] for o in outputs])

    counts = np.zeros((len(secret_labels), len(output_labels)))
    np.add.at(counts, (secret_idx, output_idx), 1)
    row_sums = counts.sum(axis=1, keepdims=True)

    return Channel(
        matrix=counts / row_sums,
        prior=row_sums.ravel() / len(secrets),
        secret_labels=secret_labels,
        output_labels=output_labels,
        secret_idx=secret_idx,
        output_idx=output_idx,
    )
