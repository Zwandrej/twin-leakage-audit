# SPDX-License-Identifier: Apache-2.0
"""Health twin cohorts: the twin-llm Synthea FHIR R4 cohorts, and a synthetic generator with a genomic layer."""

from __future__ import annotations

import json
import os
import re
import tarfile
from concurrent.futures import ProcessPoolExecutor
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

_AGE_BINS = [-1, 17, 30, 50, 65, 200]
_AGE_LABELS = ["0-17", "18-30", "31-50", "51-65", "65+"]


def _genomic_tier(prs: np.ndarray) -> np.ndarray:
    return pd.cut(prs, bins=[-np.inf, -0.5, 0.5, np.inf], labels=GENOMIC_TIERS).astype(str)


def _age_group(age) -> np.ndarray:
    return pd.cut(np.asarray(age), bins=_AGE_BINS, labels=_AGE_LABELS).astype(str)


def generate_synthetic_twins(n: int = 500, seed: int = 42) -> pd.DataFrame:
    """
    Synthetic health twin cohort with a genomic layer, the extension beyond
    twin-llm's data: its layers span all three tiers of Zwitter (2026) §4.2,
    administrative, linked clinical record and genomic.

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
        "age_group": _age_group(age),
        "sex": sex,
        "region": region,
        "primary_diagnosis": primary_diagnosis,
        "medication_count": medication_count,
        "psychosocial_risk": psychosocial_risk,
        "genomic_prs": np.round(prs, 3),
        "genomic_tier": genomic_tier,
    })


# ---------------------------------------------------------------------------
# Synthea FHIR R4 loader (the twin-llm cohorts)
# ---------------------------------------------------------------------------
LOADER_VERSION = 3
REFERENCE_DATE = date(2026, 1, 1)  # the twin-llm cohorts' Synthea reference and end date

# Synthea codes conditions in SNOMED CT. Matching is on display strings,
# checked against the twin-llm cohorts (synthea-v4-seed42). Priority order:
# the first match becomes the primary diagnosis.
_CHRONIC = [
    ("chronic_kidney_disease", re.compile(r"chronic kidney disease")),
    ("ischemic_heart_disease", re.compile(r"ischemic heart disease")),
    ("type2_diabetes", re.compile(r"(?<!pre)diabetes")),
    ("hypertension", re.compile(r"essential hypertension")),
    ("hyperlipidemia", re.compile(r"hyperlipidemia")),
    ("prediabetes", re.compile(r"prediabetes")),
    ("anemia", re.compile(r"^anemia \(disorder\)")),
]
_DIABETES = re.compile(r"(?<!pre)diabetes")
_PREDIABETES = re.compile(r"prediabetes")
_PSYCHOSOCIAL = re.compile(
    r"intimate partner abuse|criminal record|drug abuse|misuses drugs|overdose"
    r"|opioid abuse|unhealthy alcohol"
)
# Latest value of each observation a twin answers about (LOINC).
OBSERVATIONS = {
    "hba1c": "4548-4",  # Hemoglobin A1c / Hemoglobin.total in Blood, %
    "bmi": "39156-5",  # Body mass index, kg/m2
    "systolic_bp": "8480-6",  # Systolic blood pressure, mm[Hg] (a panel component)
    "phq2": "55758-7",  # PHQ-2 depression screening total score
}
_LOINC = {code: name for name, code in OBSERVATIONS.items()}


def _parse_bundle(bundle: dict) -> dict | None:
    entries = bundle.get("entry") or []
    resources = [e.get("resource", {}) for e in entries]
    patient = next((r for r in resources if r.get("resourceType") == "Patient"), None)
    if patient is None:
        return None
    med_by_url = {
        e.get("fullUrl"): e["resource"]["code"]["coding"][0]["code"]
        for e in entries
        if e.get("resource", {}).get("resourceType") == "Medication"
        and e["resource"].get("code", {}).get("coding")
    }

    displays: list[str] = []
    meds: set[str] = set()
    latest: dict[str, tuple[str, float]] = {}
    for res in resources:
        rt = res.get("resourceType")
        if rt == "Condition":
            displays.extend(c.get("display", "").lower() for c in res.get("code", {}).get("coding", []))
        elif rt == "MedicationRequest":
            if "medicationCodeableConcept" in res:
                meds.add(res["medicationCodeableConcept"]["coding"][0]["code"])
            elif "medicationReference" in res:
                ref = res["medicationReference"].get("reference")
                meds.add(med_by_url.get(ref, ref))
        elif rt == "Observation":
            when = res.get("effectiveDateTime", "")
            for part in [res, *res.get("component", [])]:
                name = _LOINC.get(part.get("code", {}).get("coding", [{}])[0].get("code"))
                value = part.get("valueQuantity", {}).get("value")
                if name and value is not None and (name not in latest or when >= latest[name][0]):
                    latest[name] = (when, float(value))

    born = date.fromisoformat(patient.get("birthDate", "1970-01-01"))
    died = patient.get("deceasedDateTime")
    until = date.fromisoformat(died[:10]) if died else REFERENCE_DATE
    address = (patient.get("address") or [{}])[0]
    postal = str(address.get("postalCode") or "")
    if postal.strip("0") == "":
        postal = ""  # Synthea writes 00000 for towns it has no postcode for

    def has(rx: re.Pattern) -> bool:
        return any(rx.search(d) for d in displays)

    return {
        "id": patient.get("id", ""),
        "age": max(0, until.year - born.year - ((until.month, until.day) < (born.month, born.day))),
        "sex": {"male": "M", "female": "F"}.get(patient.get("gender", ""), "U"),
        "postal_area": postal[:3] + "xx" if len(postal) >= 3 else "unknown",
        "primary_diagnosis": next((label for label, rx in _CHRONIC if has(rx)), "none"),
        "diabetes_status": "diabetes" if has(_DIABETES) else "prediabetes" if has(_PREDIABETES) else "none",
        "medication_count": len(meds),
        "psychosocial_risk": "yes" if has(_PSYCHOSOCIAL) else "no",
        **{name: latest[name][1] if name in latest else np.nan for name in OBSERVATIONS},
    }


def _parse_bytes(raw: bytes) -> dict | None:
    return _parse_bundle(json.loads(raw))


def _archive_shard(path: str, shard: int, shards: int) -> list[dict]:
    """Parse every shards-th bundle of a .tar.zst archive, reading it as a stream."""
    rows, k = [], 0
    with tarfile.open(path, "r:zst") as tar:
        for member in tar:
            if not member.isfile() or not member.name.endswith(".json"):
                continue
            if member.name.rsplit("/", 1)[-1] == "manifest.json":
                continue
            if k % shards == shard:
                row = _parse_bytes(tar.extractfile(member).read())
                if row:
                    rows.append(row)
            k += 1
    return rows


def _finish(rows: list[dict], source: object) -> pd.DataFrame:
    if not rows:
        raise ValueError(f"No FHIR bundle with a Patient resource found in {source}")
    df = pd.DataFrame(rows).sort_values("id", kind="stable").reset_index(drop=True)
    df.insert(df.columns.get_loc("age") + 1, "age_group", _age_group(df["age"]))
    return df


def load_fhir(source: str | Path, workers: int | None = None) -> pd.DataFrame:
    """
    Load Synthea FHIR R4 bundles: a directory of JSON files or a .tar.zst archive.

    One row per person, sorted by patient id. Conditions count if ever recorded,
    resolved or not. Observations are each person's latest value, NaN when the
    record has none. Age is at the cohort's reference date, or at death.
    Synthea produces no genomic observations, so there is no genomic layer.
    """
    source = Path(source)
    if source.is_dir():
        files = sorted(source.glob("*.json"))
        rows = [r for f in files if (r := _parse_bytes(f.read_bytes()))]
        return _finish(rows, source)
    if not source.name.endswith(".tar.zst"):
        raise ValueError(f"{source}: expected a directory of FHIR JSON files or a .tar.zst archive")
    shards = max(1, min(workers or os.cpu_count() or 1, 16))
    if shards == 1 or source.stat().st_size < 20_000_000:
        return _finish(_archive_shard(str(source), 0, 1), source)
    with ProcessPoolExecutor(shards) as pool:
        parts = pool.map(_archive_shard, [str(source)] * shards, range(shards), [shards] * shards)
        rows = [r for part in parts for r in part]
    return _finish(rows, source)


def load_cohort(archive: Path, cache_dir: Path, key: str) -> pd.DataFrame:
    """load_fhir with a per-person table cached next to the archive (never committed)."""
    cache = Path(cache_dir) / "tables" / f"{key}-loader{LOADER_VERSION}.csv"
    if cache.exists() and cache.stat().st_mtime >= Path(archive).stat().st_mtime:
        return pd.read_csv(cache, dtype={"id": str, "postal_area": str})
    df = load_fhir(archive)
    cache.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache, index=False)
    return pd.read_csv(cache, dtype={"id": str, "postal_area": str})
