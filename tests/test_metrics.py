# SPDX-License-Identifier: Apache-2.0
import json
import tarfile

import numpy as np
import pandas as pd
import pytest

from twin_leakage_audit import leakage as lk
from twin_leakage_audit.adversary import cv_map_accuracy, resubstitution_accuracy
from twin_leakage_audit.audit import (
    GENOMIC_EXPERIMENTS, TWIN_LLM_EXPERIMENTS, Experiment, Sweep, distribution, run_all, run_experiment, sweep,
)
from twin_leakage_audit.channel import estimate_channel
from twin_leakage_audit.data import generate_synthetic_twins, load_fhir
from twin_leakage_audit.governance import assess
from twin_leakage_audit.twin import NO_RECORD, HealthTwin


@pytest.mark.parametrize("k", [2, 3, 7])
def test_identity_channel_leaks_log2_k_under_uniform_prior(k):
    prior, C = np.full(k, 1 / k), np.eye(k)
    assert lk.g_leakage_bits(prior, C) == pytest.approx(np.log2(k))
    assert lk.maximal_leakage(C) == pytest.approx(np.log2(k))
    assert lk.pointwise_maximal_leakage(prior, C) == pytest.approx(np.full(k, np.log2(k)))


def test_constant_channel_leaks_nothing():
    prior = np.array([0.2, 0.3, 0.5])
    C = np.tile([0.1, 0.6, 0.3], (3, 1))
    assert lk.g_leakage_bits(prior, C) == pytest.approx(0.0)
    assert lk.maximal_leakage(C) == pytest.approx(0.0)
    assert lk.pointwise_maximal_leakage(prior, C) == pytest.approx(np.zeros(3))


def test_binary_symmetric_channel():
    prior, C = np.array([0.5, 0.5]), np.array([[0.75, 0.25], [0.25, 0.75]])
    assert lk.posterior_vulnerability(prior, C) == pytest.approx(0.75)
    assert lk.g_leakage_bits(prior, C) == pytest.approx(np.log2(1.5))
    assert lk.maximal_leakage(C) == pytest.approx(np.log2(1.5))


def test_maximal_leakage_bounds_g_leakage_for_any_prior():
    rng = np.random.default_rng(1)
    for _ in range(200):
        C = rng.dirichlet(np.ones(4), size=3)
        prior = rng.dirichlet(np.ones(3))
        assert lk.g_leakage_bits(prior, C) <= lk.maximal_leakage(C) + 1e-9


def test_channel_estimation_and_plugin_vulnerability_agree():
    secrets = ["a", "a", "a", "b", "b", "b", "b", "b"]
    outputs = ["x", "x", "y", "y", "y", "y", "x", "y"]
    ch = estimate_channel(secrets, outputs)
    assert ch.matrix == pytest.approx(np.array([[2 / 3, 1 / 3], [1 / 5, 4 / 5]]))
    assert ch.prior == pytest.approx([3 / 8, 5 / 8])
    plugin = resubstitution_accuracy(ch.secret_idx, ch.output_idx)
    assert plugin == pytest.approx(lk.posterior_vulnerability(ch.prior, ch.matrix))


def test_small_integer_answers_stay_categorical():
    ch = estimate_channel(["s"] * 6, ["0", "1", "2", "3", "4", "5"])
    assert ch.output_labels == ["0", "1", "2", "3", "4", "5"]


def test_heldout_attack_is_perfect_on_a_revealing_answer_and_near_baseline_on_noise():
    rng = np.random.default_rng(0)
    s = rng.integers(0, 3, size=3000)
    assert cv_map_accuracy(s, s) == 1.0
    noise = rng.integers(0, 3, size=3000)
    baseline = np.bincount(s).max() / len(s)
    assert abs(cv_map_accuracy(s, noise) - baseline) < 0.03


def test_heldout_never_exceeds_plugin_much():
    records = generate_synthetic_twins(n=400, seed=3)
    results, _ = run_all(records, GENOMIC_EXPERIMENTS)
    for r in results:
        assert r["heldout_accuracy"] <= r["plugin_accuracy"] + 1e-9


def test_exact_answer_leakage_equals_log2_inverse_prior_vulnerability():
    records = generate_synthetic_twins(n=500, seed=42)
    results, _ = run_all(records, experiments=GENOMIC_EXPERIMENTS[:1])
    r = results[0]
    assert r["g_leakage_plugin_bits"] == pytest.approx(np.log2(1 / r["baseline_accuracy"]), abs=1e-3)
    assert r["heldout_accuracy"] == 1.0


def test_noise_free_noisy_mode_equals_exact_values():
    records = generate_synthetic_twins(n=50, seed=0)
    noisy = HealthTwin(records, noise_scale=0.0).bulk_query("genomic_prs", "noisy")
    assert np.allclose([float(v) for v in noisy], records["genomic_prs"], atol=0.005)


def test_unsupported_modes_raise_instead_of_silently_answering_exactly():
    twin = HealthTwin(generate_synthetic_twins(n=10))
    with pytest.raises(ValueError):
        twin.bulk_query("primary_diagnosis", "noisy")
    with pytest.raises(ValueError):
        twin.bulk_query("sex", "bucketed")


def test_verdicts():
    assert assess("genomic_tier", 0.5, 0.4)["verdict"] == "FAIL"
    assert assess("genomic_tier", 0.5, 0.2)["verdict"] == "AT RISK"
    assert assess("genomic_tier", 0.2, 0.1)["verdict"] == "PASS"
    assert assess("genomic_tier", 0.5, 0.4, {3: 1.0})["verdict"] == "PASS"


def _bundle(pid, gender, birth, conditions, med_codes, observations=(), postal="02138", died=None):
    patient = {"resourceType": "Patient", "id": pid, "gender": gender, "birthDate": birth,
               "address": [{"state": "MA", "postalCode": postal}]}
    if died:
        patient["deceasedDateTime"] = died
    entries = [{"resource": patient}]
    entries += [{"resource": {"resourceType": "Condition",
                              "code": {"coding": [{"system": "http://snomed.info/sct", "display": d}]}}}
                for d in conditions]
    entries += [{"resource": {"resourceType": "MedicationRequest",
                              "medicationCodeableConcept": {"coding": [{"code": c}]}}}
                for c in med_codes]
    for when, code, value, component in observations:
        quantity = {"code": {"coding": [{"code": code}]}, "valueQuantity": {"value": value}}
        obs = {"resourceType": "Observation", "effectiveDateTime": when, "code": {"coding": [{"code": "x"}]}}
        obs.update({"component": [quantity]} if component else quantity)
        entries.append({"resource": obs})
    return {"resourceType": "Bundle", "entry": entries}


def _write_cohort(path):
    path.mkdir()
    (path / "a.json").write_text(json.dumps(_bundle(
        "a", "female", "1970-06-01",
        ["Prediabetes (finding)", "Essential hypertension (disorder)",
         "Victim of intimate partner abuse (finding)"], ["1", "2", "2"],
        [("2020-01-01T10:00:00-05:00", "4548-4", 6.1, False),
         ("2024-03-01T10:00:00-05:00", "4548-4", 5.9, False),
         ("2024-03-01T10:00:00-05:00", "8480-6", 128.0, True)])))
    (path / "b.json").write_text(json.dumps(_bundle(
        "b", "male", "2000-01-01", ["Gingivitis (disorder)"], [], postal="00000", died="2020-01-01T00:00:00Z")))
    (path / "hospital.json").write_text(json.dumps({"resourceType": "Bundle", "entry": []}))


def test_fhir_loader_reads_twin_llm_records(tmp_path):
    _write_cohort(tmp_path / "fhir")
    df = load_fhir(tmp_path / "fhir")
    assert len(df) == 2
    a, b = df.iloc[0], df.iloc[1]
    assert (a["sex"], a["age"], a["age_group"], a["postal_area"]) == ("F", 55, "51-65", "021xx")
    assert (a["primary_diagnosis"], a["diabetes_status"]) == ("hypertension", "prediabetes")
    assert a["psychosocial_risk"] == "yes"
    assert a["medication_count"] == 2
    assert a["hba1c"] == 5.9  # the latest value
    assert a["systolic_bp"] == 128.0  # read from a panel component
    assert (b["primary_diagnosis"], b["psychosocial_risk"], b["medication_count"]) == ("none", "no", 0)
    assert (b["age"], b["postal_area"]) == (20, "unknown")  # age at death; Synthea's 00000 placeholder
    assert np.isnan(b["hba1c"]) and np.isnan(b["bmi"])
    assert "genomic_prs" not in df and "genomic_tier" not in df

    results, skipped = run_all(df, TWIN_LLM_EXPERIMENTS)
    assert len(results) == len(TWIN_LLM_EXPERIMENTS) and not skipped
    _, skipped = run_all(df, GENOMIC_EXPERIMENTS)
    assert any(e.target == "genomic_tier" for e in skipped)


def test_fhir_archive_reads_like_a_directory(tmp_path):
    _write_cohort(tmp_path / "fhir")
    archive = tmp_path / "cohort.tar.zst"
    with tarfile.open(archive, "w:zst") as tar:
        tar.add(tmp_path / "fhir", arcname="fhir")
    pd.testing.assert_frame_equal(load_fhir(archive), load_fhir(tmp_path / "fhir"))


def test_missing_values_are_answered_as_no_record_in_every_mode():
    records = pd.DataFrame({"hba1c": [5.1, np.nan, 7.0]})
    twin = HealthTwin(records, noise_scale=0.5, seed=1)
    for mode in ("exact", "noisy", "bucketed", "recorded"):
        assert twin.bulk_query("hba1c", mode)[1] == NO_RECORD
    assert twin.bulk_query("hba1c", "bucketed") == ["below_5.7", NO_RECORD, "6.5_plus"]
    assert twin.bulk_query("hba1c", "recorded") == ["recorded", NO_RECORD, "recorded"]
    assert twin.bulk_query("hba1c", "withheld") == ["WITHHELD"] * 3


def test_binning_keeps_no_record_as_its_own_answer():
    outputs = [f"{v:.2f}" for v in np.linspace(0, 1, 200)] + [NO_RECORD] * 50
    ch = estimate_channel(["s"] * 250, outputs)
    assert NO_RECORD in ch.output_labels
    assert len(ch.output_labels) == 5  # 200 // 50 = 4 quantile bins, plus "no record"


def test_distribution_counts_everyone_most_exposed_first():
    dist = distribution(np.array([0.5, 1.2, 0.5, 0.0]))
    assert dist == [[1.2, 1], [0.5, 2], [0.0, 1]]


def _presence_cohort(n=2000, seed=0):
    """A cohort in which having a value at all reveals the diagnosis."""
    rng = np.random.default_rng(seed)
    status = rng.choice(["none", "prediabetes"], size=n, p=[0.7, 0.3])
    value = np.where(status == "prediabetes", rng.normal(6.0, 0.3, n), np.nan)
    return pd.DataFrame({"hba1c": value, "diabetes_status": status})


def test_noise_cannot_remove_what_the_existence_of_a_value_reveals():
    records = _presence_cohort()
    sw = sweep(records, Sweep("hba1c", "diabetes_status", "", "HbA1c", "%", (0.0, 1.0, 100.0), 1.0))
    floor = sw["floor"]["g_leakage_heldout_bits"]
    assert floor == pytest.approx(np.log2(1 / 0.7), abs=0.03)  # presence identifies the status
    for row in sw["rows"]:
        assert row["g_leakage_heldout_bits"] >= floor - 1e-9
    assert sw["rows"][-1]["utility_r2"] < 0.05


def test_recorded_mode_matches_the_sweep_floor():
    records = _presence_cohort()
    exp = Experiment("hba1c", "recorded", "diabetes_status", "")
    sw = sweep(records, Sweep("hba1c", "diabetes_status", "", "HbA1c", "%", (0.0,), 0.0))
    assert run_experiment(records, exp)["g_leakage_heldout_bits"] == sw["floor"]["g_leakage_heldout_bits"]
