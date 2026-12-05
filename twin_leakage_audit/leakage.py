# SPDX-License-Identifier: Apache-2.0
"""
Quantitative information flow metrics, all in bits.

  g-leakage, identity gain (Smith 2009; Alvim et al. 2012)
  maximal leakage (Issa, Wagner & Kamath 2020)
  pointwise maximal leakage (Saeidian, Cervia, Oechtering & Skoglund 2023)
"""

from __future__ import annotations

import numpy as np


def prior_vulnerability(prior: np.ndarray) -> float:
    """V(pi) = max_x pi[x]: the chance of guessing the secret with no answer."""
    return float(np.max(prior))


def posterior_vulnerability(prior: np.ndarray, channel: np.ndarray) -> float:
    """V(pi, C) = sum_y max_x pi[x] C[x, y]: the optimal guess rate after the answer."""
    return float(np.sum(np.max(prior[:, None] * channel, axis=0)))


def g_leakage_bits(prior: np.ndarray, channel: np.ndarray) -> float:
    """log2(V(pi, C) / V(pi)); zero when the answer adds nothing to the prior."""
    return vulnerability_to_bits(posterior_vulnerability(prior, channel), prior)


def vulnerability_to_bits(posterior: float, prior: np.ndarray) -> float:
    return float(np.log2(max(posterior / prior_vulnerability(prior), 1.0)))


def maximal_leakage(channel: np.ndarray) -> float:
    """log2(sum_y max_x C[x, y]): an upper bound over all priors and gain functions."""
    return float(np.log2(max(np.sum(np.max(channel, axis=0)), 1.0)))


def pointwise_maximal_leakage(prior: np.ndarray, channel: np.ndarray) -> np.ndarray:
    """
    PML for each answer y: log2 max_x P(x | y) / P(x) = log2 max_x C[x, y] / P(y).

    Indexed by answer, so a person's own figure is pml[their answer]: how many
    bits the answer they actually received revealed about them.
    """
    p_y = prior @ channel
    ratio = np.divide(channel.max(axis=0), p_y, out=np.ones_like(p_y), where=p_y > 0)
    return np.log2(np.maximum(ratio, 1.0))
