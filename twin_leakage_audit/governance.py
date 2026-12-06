# SPDX-License-Identifier: Apache-2.0
"""
Three-tier governance for digital health twin answers.

Tiers follow the anonymisability criterion of:

  Zwitter, A. (2026). "Bringing Data Autonomy and Digital Sovereignty to the
  European Health Data Space." Yearbook on Data Autonomy 1(1). University of
  Groningen Press. https://doi.org/10.21827/yoda.2026.43868

  §3.2  layered data sensitivity: sensitivity follows linkability, not category
  §3.4  controlled data mobility: what may move depends on what is moved
  §4.2  the three tiers and their access conditions
  §4.3  the secure processing environment's export verification

The paper defines the tiers qualitatively. The bit thresholds below are
illustrative policy parameters, not taken from the paper: the most an
individual-level answer may reveal about an attribute of that tier and still
pass export verification. A threshold of t bits means an adversary's chance
of guessing the attribute may rise by at most a factor of 2**t.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SensitivityTier:
    tier: int
    name: str
    attributes: tuple[str, ...]
    threshold_bits: float
    condition: str
    summary: str = ""  # plain-language definition, shown in the explorer


TIERS: tuple[SensitivityTier, ...] = (
    SensitivityTier(
        tier=1,
        name="Anonymisable",
        attributes=("age", "age_group", "sex", "region", "postal_area"),
        threshold_bits=2.5,
        condition=(
            "Capable of anonymisation (Recital 26 GDPR). Aggregated output with "
            "rare-condition suppression may move via HealthData@EU (Art. 75 EHDS), "
            "under a data permit (Art. 68) and data minimisation (Art. 66)."
        ),
        summary=(
            "Data that can be anonymised, such as demographics. Aggregated results may "
            "leave the secure environment under a data permit."
        ),
    ),
    SensitivityTier(
        tier=2,
        name="Pseudonymisable, not anonymisable in practice",
        attributes=(
            "primary_diagnosis", "diabetes_status", "medication_count", "psychosocial_risk",
            "hba1c", "bmi", "systolic_bp", "phq2",
        ),
        threshold_bits=0.8,
        condition=(
            "Linked health records (Art. 4(5) GDPR). Individual-level access only "
            "inside a secure processing environment (Art. 73 EHDS) with the Art. 66 "
            "necessity justification; raw records leave only under HealthData@EU "
            "controls (Art. 75); GDPR Art. 9(2)(j)."
        ),
        summary=(
            "Linked clinical records: diagnoses, lab values, medications, screening scores. "
            "They can be pseudonymised but not anonymised in practice, so individual-level "
            "data stays inside a secure processing environment."
        ),
    ),
    SensitivityTier(
        tier=3,
        name="Non-anonymisable",
        attributes=("genomic_prs", "genomic_tier"),
        threshold_bits=0.3,
        condition=(
            "Genomic and omics data (Art. 51(1)(f)-(g) EHDS) and integrated personal "
            "models. Held only in the enhanced HDAB's regional SPE (Arts. 55, 73; "
            "Art. 51(4) additional safeguards). Individual-level data never leaves; "
            "only outputs verified as non-identifiable may be exported."
        ),
        summary=(
            "Data that cannot be anonymised at all: genomic and omics data, integrated "
            "personal models. Individual-level data never leaves; only outputs verified as "
            "non-identifiable may. twin-llm has no such data, so only the genomic extension "
            "tests this tier."
        ),
    ),
)
# The twin-llm cohorts have no genomic layer, so Tier 3 is exercised only by the
# synthetic genomic extension, where a polygenic score stands in for the genomic
# layer of an integrated twin. A score from commonly studied loci alone could be
# argued to be Tier 2 (§4.2).

_BY_ATTRIBUTE = {a: t for t in TIERS for a in t.attributes}


def get_tier(attribute: str) -> SensitivityTier | None:
    return _BY_ATTRIBUTE.get(attribute)


def assess(
    target: str,
    plugin_bits: float,
    heldout_bits: float,
    thresholds: dict[int, float] | None = None,
) -> dict:
    """
    Verdict on what an answer reveals about `target`, judged by the target's tier.

    FAIL     the held-out attack alone exceeds the threshold (demonstrated)
    AT RISK  only the conservative plug-in estimate exceeds it
    PASS     both estimates are within it
    """
    tier = get_tier(target)
    if tier is None:
        raise KeyError(f"no tier assigned to attribute {target!r}")
    threshold = (thresholds or {}).get(tier.tier, tier.threshold_bits)
    if heldout_bits > threshold:
        verdict = "FAIL"
    elif plugin_bits > threshold:
        verdict = "AT RISK"
    else:
        verdict = "PASS"
    return {
        "target_tier": tier.tier,
        "target_tier_name": tier.name,
        "threshold_bits": threshold,
        "verdict": verdict,
    }
