# SPDX-License-Identifier: Apache-2.0
"""Held-out attack: a cross-validated Bayes-optimal (MAP) guesser."""

from __future__ import annotations

import numpy as np


def resubstitution_accuracy(secret_idx: np.ndarray, output_idx: np.ndarray) -> float:
    """MAP guess rate fitted and scored on the same people (= plug-in V(pi, C))."""
    counts = np.zeros((secret_idx.max() + 1, output_idx.max() + 1))
    np.add.at(counts, (secret_idx, output_idx), 1)
    return float(counts.max(axis=0).sum() / len(secret_idx))


def cv_map_accuracy(
    secret_idx: np.ndarray, output_idx: np.ndarray, k: int = 5, seed: int = 0
) -> float:
    """
    k-fold accuracy of the MAP rule "guess the most frequent secret for this answer".

    Under the identity gain function this rule is the optimal adversary, so its
    held-out accuracy is an attack actually achieved on unseen people: a lower
    bound on posterior vulnerability, where the plug-in estimate is biased upward.
    Answers unseen in training fall back to the training majority secret.
    """
    n = len(secret_idx)
    n_s, n_o = secret_idx.max() + 1, output_idx.max() + 1
    folds = np.array_split(np.random.default_rng(seed).permutation(n), max(2, min(k, n)))

    correct = 0
    for test in folds:
        train = np.ones(n, dtype=bool)
        train[test] = False
        counts = np.zeros((n_s, n_o))
        np.add.at(counts, (secret_idx[train], output_idx[train]), 1)
        majority = np.bincount(secret_idx[train], minlength=n_s).argmax()
        seen = counts.sum(axis=0) > 0
        guess = np.where(seen, counts.argmax(axis=0), majority)
        correct += int((guess[output_idx[test]] == secret_idx[test]).sum())
    return correct / n
