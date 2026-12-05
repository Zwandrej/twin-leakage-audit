<!-- SPDX-License-Identifier: Apache-2.0 -->
# twin-leakage-audit

**Measure what a digital health twin's answer reveals about the person, in bits, and check it
against a three-tier governance framework for the European Health Data Space.**

A twin answers questions about one person: their diagnosis, their medication, their genomic risk.
`twin-leakage-audit` asks of every answer: *how much more can someone guess about this person after
seeing it?* It reports that for the cohort on average and for each person, then checks the result
against the limit of the tier the protected attribute belongs to. It is a working prototype of the
export check that an enhanced Health Data Access Body would run on twin answers before they leave a
secure processing environment (Zwitter 2026, §4.3).

It addresses Line 04 (*Sharing*) of the Open Science Foundation call
[Verifiable privacy for digital health twins](https://opening.science/apply/health-twin-privacy-2026):
a person-held measure of what twin answers reveal.

## Normative basis

> Zwitter, A. (2026). "Bringing Data Autonomy and Digital Sovereignty to the European Health Data
> Space." *Yearbook on Data Autonomy* 1(1). University of Groningen Press.
> <https://doi.org/10.21827/yoda.2026.43868>

| Paper | What the tool does with it |
|---|---|
| §3.2 Layered sensitivity: sensitivity follows linkability, not category | Judges an answer by the most sensitive attribute it reveals, not only by its own category |
| §3.4 Controlled data mobility | Decides, per answer, whether it may leave the secure processing environment |
| §4.2 Three tiers by anonymisability | Assigns every attribute a tier and a leakage limit |
| §4.3 Export verification in the SPE | The audit is that verification, in bits |

| Tier (§4.2) | Attributes in the synthetic twin | Limit | Condition in the paper |
|---|---|---|---|
| 1 · Anonymisable | age group, sex, region | 2.5 bits | Aggregated output may move via HealthData@EU (Art. 75 EHDS) under a data permit (Art. 68) |
| 2 · Pseudonymisable, not anonymisable in practice | diagnosis, medication count, psychosocial risk | 0.8 bits | Individual-level access only inside an SPE (Art. 73) with the Art. 66 necessity justification |
| 3 · Non-anonymisable | polygenic risk score, genomic risk tier | 0.3 bits | Held in the enhanced HDAB's regional SPE (Arts. 55, 73; 51(4)); individual-level data never leaves |

**The limits are illustrative policy parameters, not taken from the paper**, which defines the tiers
qualitatively. A limit of *t* bits means an attacker's chance of guessing the attribute may rise by at
most 2<sup>*t*</sup> times: 0.3 bits is 1.23×, 0.8 bits is 1.74×. Set your own with `--thresholds`.
The polygenic score stands in for the genomic layer of an integrated twin; a score from commonly
studied loci alone could be argued to be Tier 2 (§4.2).

## Results

All figures below are rebuilt by `python demo.py --figures` (n = 500 synthetic twins, seed 42).

### 1. Making one person's genomic answer safe removes almost all of its signal

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/privacy_utility-dark.svg">
  <img alt="Leakage about the genomic risk tier against the share of the score's signal kept, one point per noise level. Leakage falls under the 0.3-bit Tier 3 limit only at noise b = 3, where 6% of the signal is left." src="results/figures/privacy_utility-light.svg">
</picture>

The twin releases a person's polygenic score with Laplace noise of scale *b*. Only at *b* = 3 does
what it reveals about their genomic risk tier fall under the Tier 3 limit, and by then
**r² = 0.058: 94% of the score's signal is gone.** This is the deciding experiment: if a noise level
existed that kept most of the signal and stayed under the limit, the paper's bright line for Tier 3
(individual-level data stays in the SPE; only aggregates leave, §4.2) would be unnecessary for this
kind of answer. In this sweep it does not exist.

### 2. What each answer reveals, against its tier's limit

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/leakage_by_experiment-dark.svg">
  <img alt="Dot plot of g-leakage for 14 twin answers with each tier's limit. All four genomic answers exceed the Tier 3 limit; bucketed medication count exceeds the Tier 2 limit; the rest pass." src="results/figures/leakage_by_experiment-light.svg">
</picture>

| Answer → target | Target tier | Held-out bits | Plug-in bits | Limit | People over limit | Verdict |
|---|---|---|---|---|---|---|
| `age_group [exact]` | 1 | 1.766 | 1.766 | 2.5 | 0% | PASS |
| `sex [exact]` | 1 | 0.916 | 0.916 | 2.5 | 0% | PASS |
| `primary_diagnosis [exact]` | 2 | 0.708 | 0.708 | 0.8 | 39% | PASS |
| `primary_diagnosis [bucketed]` | 2 | 0.113 | 0.156 | 0.8 | 39% | PASS |
| `medication_count [bucketed]` | 2 | 1.000 | 1.000 | 0.8 | 100% | FAIL |
| `psychosocial_risk [exact]` | 2 | 0.184 | 0.184 | 0.8 | 12% | PASS |
| `genomic_tier [exact]` | 3 | 1.272 | 1.272 | 0.3 | 100% | FAIL |
| `genomic_tier [bucketed]` | 3 | 0.790 | 0.790 | 0.3 | 100% | FAIL |
| `genomic_prs [noisy] → genomic_tier` | 3 | 0.958 | 0.958 | 0.3 | 100% | FAIL |
| `genomic_prs [bucketed] → genomic_tier` | 3 | 0.501 | 0.501 | 0.3 | 100% | FAIL |
| `primary_diagnosis [bucketed] → genomic_tier` | 3 | 0.183 | 0.183 | 0.3 | 100% | PASS |
| `medication_count [exact] → genomic_tier` | 3 | 0.094 | 0.158 | 0.3 | 61% | PASS |
| `primary_diagnosis [exact] → psychosocial_risk` | 2 | 0.000 | 0.000 | 0.8 | 7% | PASS |
| `age_group [exact] → genomic_tier` | 3 | 0.000 | 0.000 | 0.3 | 49% | PASS |

Exact answers about an attribute are calibration anchors: their leakage is log₂(1/V(π)) by
construction, so they mostly show how skewed the attribute is. The last four rows test §3.2:
a diagnosis or medication answer is judged by what it reveals about the genomic layer.

### 3. An answer can pass on average and still expose individuals

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/per_person-dark.svg">
  <img alt="Three panels of bits revealed per person, most exposed first, with the cohort average and the tier limit. Exact diagnosis: 39% of people over the limit although the average passes. Psychosocial risk: 12%. Diagnosis has/none about the genomic tier: 100%." src="results/figures/per_person-light.svg">
</picture>

The exact diagnosis answer passes on average (0.708 < 0.8 bits), yet the 39% of people with a
diagnosis other than "none" each have more than the limit revealed, up to 4 bits for rare diagnoses.
The diagnosis-to-psychosocial answer reveals 0.000 bits on average, because the best single guess
never changes, while the answer still makes "yes" up to 3.3× more likely for some people. An average
measure misses both. Pointwise maximal leakage gives each person their own figure, which is what
Line 04 asks for.

### Interactive explorer

**[Open the live explorer](https://zwandrej.github.io/twin-leakage-audit/results/explorer.html)**
to change the tier limits and the noise level, inspect any answer, and see each person's exposure.
It has a table view of every number. The page is [`results/explorer.html`](results/explorer.html), a
single file with no network access that `python demo.py --figures` rebuilds and that also works
opened locally.

## Quick start

```bash
git clone https://github.com/Zwandrej/twin-leakage-audit.git
cd twin-leakage-audit
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install --no-deps -e .
python demo.py --figures   # rebuilds results/: audit.json, sweep.json, figures/, explorer.html
pytest                     # 16 tests, including a rebuild of the committed results
```

The pinned set in `requirements.txt` is the one the committed results were built with (Python 3.14).
For a looser install, `pip install -e ".[viz]"` needs only numpy, pandas and matplotlib.

```
python demo.py --help
  --fhir DIR            directory of Synthea FHIR R4 bundles
  --n N                 synthetic cohort size (default 500)
  --seed SEED           random seed (default 42)
  --noise NOISE         Laplace scale b for noisy answers (default 0.3)
  --thresholds T1,T2,T3 per-tier limits in bits (default 2.5,0.8,0.3)
  --out-dir OUT_DIR     output directory (default results)
  --figures             also draw figures and the explorer (needs matplotlib)
```

### On the call's own synthetic cohort

The loader reads the Synthea FHIR R4 evaluation cohort that ships with
[Opening-Science/twin-llm](https://github.com/Opening-Science/twin-llm) (37 patients, Synthea v4.0.0,
seed 42):

```bash
gh release download eval-cohort-v1 -R Opening-Science/twin-llm
mkdir -p cohort && zstd -dc eval-cohort-synthea-v4-seed42-20260101.tar.zst | tar -x -C cohort
python demo.py --fhir cohort/fhir --out-dir results-fhir
```

Synthea codes conditions in SNOMED CT; the loader maps them by display text to a primary chronic
diagnosis, counts distinct medications, and flags psychosocial findings that Synthea records
(intimate partner abuse, criminal record, drug misuse, overdose, unhealthy alcohol use). Synthea has
no genomic observations, so the seven genomic experiments are skipped rather than run on invented
values. On this cohort the exact diagnosis answer fails Tier 2 (2.0 bits held-out), and bucketed
medication count is AT RISK: the plug-in estimate is over the limit (0.85 bits) but no held-out
attack succeeded. With 37 people this run checks the pipeline on real FHIR, not a population claim.

## How it measures

For each answer, the tool estimates the channel C[x, y] = P(answer y | secret x) from one
(secret, answer) pair per person, with numeric answers binned into quantiles.

| Measure | Definition | Reference |
|---|---|---|
| g-leakage | log₂(V(π, C) / V(π)), identity gain: the rise in the optimal guess rate | Smith 2009; Alvim et al. 2012 |
| maximal leakage | log₂ Σ<sub>y</sub> max<sub>x</sub> C[x, y]: a bound over all priors and gain functions | Issa, Wagner & Kamath 2020 |
| pointwise maximal leakage | log₂ max<sub>x</sub> P(x \| y) / P(x), for the answer *y* each person received | Saeidian et al. 2023 |

g-leakage is reported twice. **Plug-in**: the optimal guesser fitted and scored on everyone, which is
biased upward and so conservative. **Held-out**: the same guesser scored with 5-fold cross-validation
on people it was not fitted to, an attack actually achieved and so a lower bound. **FAIL** means the
held-out attack alone exceeds the limit; **AT RISK** means only the plug-in estimate does.

## Limitations

- The genomic layer is synthetic: a normal polygenic score with three risk tiers cut at ±0.5, and
  diagnosis risk of 0.18, 0.38 and 0.65 by tier. The noise sweep depends only on the score and the
  cut-offs. In it the answer and the protected tier carry the same information, so signal and leakage
  cannot separate; the sweep measures how steep that cost is.
- Each answer is assessed alone. What repeated or combined answers reveal over a lifetime (privacy
  odometers, composition) is not yet measured.
- Free-text and derived answers, which Line 04 names, are not yet covered.
- Per-person PML is a plug-in estimate and is biased upward for small groups; the 49% for age → genomic
  tier is partly a real age effect (the synthetic score drifts with age) and partly that bias.
- The FHIR mapping matches Synthea's display strings and counts a condition if it was ever recorded.

## Layout

```
twin_leakage_audit/
  data.py        synthetic cohort and Synthea FHIR R4 loader
  twin.py        the twin: exact / noisy / bucketed / withheld answers
  channel.py     channel estimation from (secret, answer) pairs
  leakage.py     g-leakage, maximal leakage, pointwise maximal leakage
  adversary.py   plug-in and cross-validated optimal guesser
  governance.py  the three tiers of Zwitter (2026) §4.2 and verdicts
  audit.py       the experiments and the noise sweep
  report.py      text report
  viz.py         figures (light and dark SVG)
  explorer.py    interactive results page
  cli.py         command line
demo.py          python demo.py --figures rebuilds results/
tests/           metric checks against analytic values, loader, rebuild of results/
```

## Citation

```bibtex
@software{zwitter2026twinleakage,
  author  = {Zwitter, Andrej},
  title   = {twin-leakage-audit: measuring what digital health twin answers reveal},
  year    = {2026},
  url     = {https://github.com/Zwandrej/twin-leakage-audit},
  license = {Apache-2.0}
}
```

The governance framework it implements:

```bibtex
@article{zwitter2026ehds,
  author  = {Zwitter, Andrej},
  title   = {Bringing Data Autonomy and Digital Sovereignty to the European Health Data Space},
  journal = {Yearbook on Data Autonomy},
  volume  = {1},
  number  = {1},
  year    = {2026},
  doi     = {10.21827/yoda.2026.43868},
  url     = {https://ugp.rug.nl/yoda/article/view/43868}
}
```

## Licence

Code: Apache-2.0 ([LICENSE](LICENSE)). Generated results and figures in `results/`: CC-BY-4.0
(see [REUSE.toml](REUSE.toml)). Every source file carries an SPDX tag.
