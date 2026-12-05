# SPDX-License-Identifier: Apache-2.0
import json

import numpy as np
import pytest

from twin_leakage_audit import leakage as lk
from twin_leakage_audit.adversary import cv_map_accuracy, resubstitution_accuracy
from twin_leakage_audit.audit import EXPERIMENTS, run_all
from twin_leakage_audit.channel import estimate_channel
from twin_leakage_audit.data import generate_synthetic_twins, load_fhir_dir
from twin_leakage_audit.governance import assess
from twin_leakage_audit.twin import HealthTwin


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
    results, _ = run_all(records)
    for r in results:
        assert r["heldout_accuracy"] <= r["plugin_accuracy"] + 1e-9


def test_exact_answer_leakage_equals_log2_inverse_prior_vulnerability():
    records = generate_synthetic_twins(n=500, seed=42)
    results, _ = run_all(records, experiments=EXPERIMENTS[:1])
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


def _bundle(gender, birth, conditions, med_codes):
    entries = [{"resource": {"resourceType": "Patient", "gender": gender, "birthDate": birth,
                             "address": [{"state": "MA"}]}}]
    entries += [{"resource": {"resourceType": "Condition",
                              "code": {"coding": [{"system": "http://snomed.info/sct", "display": d}]}}}
                for d in conditions]
    entries += [{"resource": {"resourceType": "MedicationRequest",
                              "medicationCodeableConcept": {"coding": [{"code": c}]}}}
                for c in med_codes]
    return {"resourceType": "Bundle", "entry": entries}


def test_fhir_loader_reads_snomed_conditions_and_adds_no_genomic_layer(tmp_path):
    (tmp_path / "a.json").write_text(json.dumps(_bundle(
        "female", "1970-06-01",
        ["Prediabetes (finding)", "Essential hypertension (disorder)",
         "Victim of intimate partner abuse (finding)"], ["1", "2", "2"])))
    (tmp_path / "b.json").write_text(json.dumps(_bundle("male", "2000-01-01", ["Gingivitis (disorder)"], [])))
    (tmp_path / "hospital.json").write_text(json.dumps({"resourceType": "Bundle", "entry": []}))

    df = load_fhir_dir(tmp_path)
    assert len(df) == 2
    a, b = df.iloc[0], df.iloc[1]
    assert (a["sex"], a["age"], a["age_group"]) == ("F", 55, "51-65")
    assert a["primary_diagnosis"] == "hypertension"
    assert a["psychosocial_risk"] == "yes"
    assert a["medication_count"] == 2
    assert (b["primary_diagnosis"], b["psychosocial_risk"], b["medication_count"]) == ("none", "no", 0)
    assert "genomic_prs" not in df and "genomic_tier" not in df

    results, skipped = run_all(df)
    assert results and any(e.target == "genomic_tier" for e in skipped)
