# SPDX-License-Identifier: Apache-2.0
"""Health twin cohorts: a built-in synthetic generator and a Synthea FHIR R4 loader."""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

DIAGNOSES = [
    "hypertension",
    "type2_diabetes",
    "coronary_artery_disease",
    "chronic_kidney_disease",
    "asthma",
    "depression",
]
GENOMIC_TIERS = ["low_risk", "moderate_risk", "high_risk"]
REGIONS = ["central", "northern", "southern", "western", "eastern"]

_AGE_BINS = [0, 30, 50, 65, 200]
_AGE_LABELS = ["18-30", "31-50", "51-65", "65+"]


def _genomic_tier(prs: np.ndarray) -> np.ndarray:
    return pd.cut(prs, bins=[-np.inf, -0.5, 0.5, np.inf], labels=GENOMIC_TIERS).astype(str)


def generate_synthetic_twins(n: int = 500, seed: int = 42) -> pd.DataFrame:
    """
    Synthetic health twin cohort whose layers span the three tiers of
    Zwitter (2026) §4.2: administrative, linked clinical record, genomic.

    The genomic layer (polygenic risk score and its risk tier) is the only
    genomic signal in the cohort; diagnosis risk rises with it, so clinical
    answers carry indirect information about the genomic layer.
    """
    rng = np.random.default_rng(seed)

    age = rng.integers(18, 85, size=n)
    sex = rng.choice(["M", "F"], size=n)
    region = rng.choice(REGIONS, size=n)

    prs = rng.normal(0, 1, size=n) + (age - 50) * 0.008
    genomic_tier = _genomic_tier(prs)

    p_dx = np.select(
        [genomic_tier == "high_risk", genomic_tier == "moderate_risk"], [0.65, 0.38], 0.18
    )
    has_dx = rng.random(n) < p_dx
    primary_diagnosis = np.where(has_dx, rng.choice(DIAGNOSES, size=n), "none")
    medication_count = np.where(
        has_dx, rng.integers(1, 6, size=n), rng.integers(0, 2, size=n)
    ).astype(int)

    p_psy = np.where(primary_diagnosis == "depression", 0.45, 0.10)
    psychosocial_risk = np.where(rng.random(n) < p_psy, "yes", "no")

    return pd.DataFrame({
        "age": age,
        "age_group": pd.cut(age, bins=_AGE_BINS, labels=_AGE_LABELS).astype(str),
        "sex": sex,
        "region": region,
        "primary_diagnosis": primary_diagnosis,
        "medication_count": medication_count,
        "psychosocial_risk": psychosocial_risk,
        "genomic_prs": np.round(prs, 3),
        "genomic_tier": genomic_tier,
    })


# ---------------------------------------------------------------------------
# Synthea FHIR R4 loader
# ---------------------------------------------------------------------------
# Synthea codes conditions in SNOMED CT. Matching is on its display strings,
# checked against the twin-llm evaluation cohort (synthea-v4-seed42).
# Priority order: the first match becomes the primary diagnosis.
_CHRONIC = [
    ("chronic_kidney_disease", re.compile(r"chronic kidney disease")),
    ("ischemic_heart_disease", re.compile(r"ischemic heart disease")),
    ("type2_diabetes", re.compile(r"diabetes mellitus type 2|type (2|ii) diabetes")),
    ("hypertension", re.compile(r"essential hypertension")),
    ("hyperlipidemia", re.compile(r"hyperlipidemia")),
    ("prediabetes", re.compile(r"prediabetes")),
    ("anemia", re.compile(r"^anemia \(disorder\)")),
]
_PSYCHOSOCIAL = re.compile(
    r"intimate partner abuse|criminal record|drug abuse|misuses drugs|overdose"
    r"|opioid abuse|unhealthy alcohol"
)


def _first_display(resource: dict) -> list[str]:
    return [c.get("display", "").lower() for c in resource.get("code", {}).get("coding", [])]


def _parse_bundle(bundle: dict, reference_date: date) -> dict | None:
    entries = bundle.get("entry", [])
    med_by_url = {
        e.get("fullUrl"): e["resource"]["code"]["coding"][0]["code"]
        for e in entries
        if e.get("resource", {}).get("resourceType") == "Medication"
        and e["resource"].get("code", {}).get("coding")
    }

    patient = None
    displays: list[str] = []
    meds: set[str] = set()
    for e in entries:
        res = e.get("resource", {})
        rt = res.get("resourceType")
        if rt == "Patient" and patient is None:
            patient = res
        elif rt == "Condition":
            displays.extend(_first_display(res))
        elif rt == "MedicationRequest":
            if "medicationCodeableConcept" in res:
                meds.add(res["medicationCodeableConcept"]["coding"][0]["code"])
            elif "medicationReference" in res:
                ref = res["medicationReference"].get("reference")
                meds.add(med_by_url.get(ref, ref))

    if patient is None:
        return None

    born = date.fromisoformat(patient.get("birthDate", "1970-01-01"))
    age = (reference_date - born).days // 365
    sex = {"male": "M", "female": "F"}.get(patient.get("gender", ""), "U")
    state = (patient.get("address") or [{}])[0].get("state", "unknown").lower()

    primary = next(
        (label for label, rx in _CHRONIC if any(rx.search(d) for d in displays)), "none"
    )
    psychosocial = "yes" if any(_PSYCHOSOCIAL.search(d) for d in displays) else "no"

    return {
        "age": age,
        "sex": sex,
        "region": state,
        "primary_diagnosis": primary,
        "medication_count": len(meds),
        "psychosocial_risk": psychosocial,
    }


def load_fhir_dir(path: str | Path, reference_date: str = "2026-01-01") -> pd.DataFrame:
    """
    Load a directory of Synthea FHIR R4 bundles (one JSON file per patient).

    Synthea produces no genomic observations, so the genomic layer is absent:
    genomic experiments are skipped for FHIR input rather than filled with
    invented values. Conditions count if ever recorded, resolved or not.
    """
    ref = date.fromisoformat(reference_date)
    files = sorted(Path(path).glob("*.json"))
    if not files:
        raise FileNotFoundError(f"No JSON files found in {path}")

    rows = [r for f in files if (r := _parse_bundle(json.loads(f.read_text()), ref))]
    if not rows:
        raise ValueError(f"No FHIR bundle with a Patient resource found in {path}")

    df = pd.DataFrame(rows)
    df.insert(1, "age_group", pd.cut(df["age"], bins=_AGE_BINS, labels=_AGE_LABELS).astype(str))
    return df
