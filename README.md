<!-- SPDX-License-Identifier: Apache-2.0 -->
# twin-leakage-audit

**Measure what a digital health twin's answers reveal about the person, in bits and person by
person, on the call's own [twin-llm](https://github.com/Opening-Science/twin-llm) data, and check it
against a three-tier governance framework for the European Health Data Space.**

A twin answers questions about one person: their diagnosis, their latest HbA1c, their medicines.
`twin-leakage-audit` asks of every answer: *how much more can someone guess about this person after
seeing it?* It reports that for the cohort on average and for each person, then checks it against
the limit of the tier the protected attribute belongs to. It is a working prototype of the export
check an enhanced Health Data Access Body would run on twin answers before they leave a secure
processing environment (Zwitter 2026, §4.3).

It addresses Line 04 (*Sharing*) of the Open Science Foundation call
[Verifiable privacy for digital health twins](https://opening.science/apply/health-twin-privacy-2026):
a measure, kept by the person, of what twin answers reveal about them.

**[Open the interactive explorer](https://zwandrej.github.io/twin-leakage-audit/results/explorer.html)**:
switch between datasets, change the tier limits and the noise, and see each person's exposure.

## Normative basis

> Zwitter, A. (2026). "Bringing Data Autonomy and Digital Sovereignty to the European Health Data
> Space." *Yearbook on Data Autonomy* 1(1). University of Groningen Press.
> <https://doi.org/10.21827/yoda.2026.43868>

| Paper | What the tool does with it |
|---|---|
| §3.2 Layered sensitivity: sensitivity follows linkability, not category | Judges an answer by what it reveals about another attribute, not only by its own category |
| §3.4 Controlled data mobility | Decides, per answer, whether it may leave the secure processing environment |
| §4.2 Three tiers by anonymisability | Assigns every attribute a tier and a leakage limit |
| §4.3 Export verification in the SPE | The audit is that verification, in bits |

The tiers sort health data by how far it can be anonymised. **Tier 1** can be anonymised
(demographics); aggregated results may leave under a data permit. **Tier 2** can be pseudonymised but
not anonymised in practice (linked clinical records: diagnoses, lab values, medications); individual-level
data stays inside a secure processing environment. **Tier 3** cannot be anonymised at all (genomic and
omics data, integrated personal models); individual-level data never leaves. Because sensitivity
follows linkability (§3.2), an answer is judged by the tier of the attribute it reveals something about,
not by what it states: an age group is Tier 1 data, but what it reveals about diabetes status is held to
the Tier 2 limit. Re-identification research is the reason linkability matters: a handful of ordinary
attributes single out almost anyone (Rocher, Hendrickx & de Montjoye 2019).

| Tier (§4.2) | Attributes audited | Limit | Condition in the paper |
|---|---|---|---|
| 1 · Anonymisable | age group, sex, postal area | 2.5 bits | Aggregated output may move via HealthData@EU (Art. 75 EHDS) under a data permit (Art. 68) |
| 2 · Pseudonymisable, not anonymisable in practice | diagnosis, diabetes status, medication count, psychosocial risk, HbA1c, BMI, blood pressure | 0.8 bits | Individual-level access only inside an SPE (Art. 73) with the Art. 66 necessity justification |
| 3 · Non-anonymisable | genomic risk (extension only: twin-llm has no genomic data) | 0.3 bits | Held in the enhanced HDAB's regional SPE (Arts. 55, 73; 51(4)); individual-level data never leaves |

**The limits are illustrative policy parameters, not taken from the paper**, which defines the tiers
qualitatively. A limit of *t* bits means an attacker's chance of guessing the attribute may rise by at
most 2<sup>*t*</sup> times: 0.8 bits is 1.74×. Set your own with `--thresholds` or in the explorer.

## Data

| Dataset | What it is | Role |
|---|---|---|
| **twin-llm cohort · 10,000 people** | twin-llm release [`cohort-synthea-v4-seed42-10k`](https://github.com/Opening-Science/twin-llm/releases/tag/cohort-synthea-v4-seed42-10k): Synthea v4, seed 42, 11,551 FHIR R4 records including people who died. 925 MB | **Main results** |
| twin-llm evaluation cohort · 37 people | twin-llm release [`eval-cohort-v1`](https://github.com/Opening-Science/twin-llm/releases/tag/eval-cohort-v1), the cohort twin-llm itself evaluates on. 5 MB | Quick run and CI check; too small for stable estimates |
| Extension · genomic layer | A synthetic generator in this repository with a polygenic score and risk tier | Tests Tier 3, which twin-llm's data cannot |

The cohorts are downloaded from twin-llm's releases on first run, checked against their pinned
SHA-256 and read straight from the archive; nothing is unpacked to disk and no record is copied
into this repository, only the audit results. Per person the loader takes age (at the cohort's
reference date, 2026-01-01, or at death), sex, the first three digits of the postcode, a primary
chronic diagnosis and diabetes status from Synthea's SNOMED conditions, the number of distinct
medicines, psychosocial findings Synthea records (intimate partner abuse, criminal record, drug
misuse, overdose, unhealthy alcohol use), and the latest HbA1c, BMI, systolic blood pressure and
PHQ-2 score. A value the record does not hold is answered as "no record".

## Results on twin-llm's 10,000-person cohort

All numbers and figures are rebuilt by `python demo.py --figures` (n = 11,551, seed 42).

### 1. Noise hides the HbA1c value, not that there is one

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/privacy_utility-dark.svg">
  <img alt="Leakage about diabetes status against the share of the HbA1c signal kept, one point per noise level. The cohort average stays under the 0.8-bit Tier 2 limit throughout, between 0.69 and 0.54 bits. The 95th-percentile person stays over it at every noise level, between 2.29 and 1.38 bits, and 42% of people are over the limit at every level." src="results/figures/privacy_utility-light.svg">
</picture>

The twin answers "what is my latest HbA1c?" with Laplace noise of scale *b*, and "no record" when
there is none. The deciding experiment tests one prediction: *if noise were enough to make
individual-level lab answers exportable, some noise level would bring every person under the Tier 2
limit for what the answer reveals about their diabetes status.* On twin-llm's 11,551 records no
level does. From *b* = 0 to *b* = 8 %, while the value loses 99% of its signal (r² from 1.00 to
0.01), **the same 4,879 people, everyone with an HbA1c result, stay over the limit.** Whether a
result exists already makes "prediabetes" 2.4× more likely (1.24 bits): in this cohort every
prediabetic person and 84% of diabetic people have one, against 3% of the rest. The cohort average
passes throughout (0.69 to 0.54 bits), so **an export check that looks only at averages would
release these answers.**

The result does not hinge on the illustrative limit: every person with a result has more than
1.05 bits revealed at every noise level, everyone without one 0.74 bits, so for any Tier 2 limit
between 0.75 and 1.04 bits the people over it are exactly those with a result. What protects them
is a policy on the existence of a record, such as answering only inside the SPE, not noise on its
value. That is §3.2's point that sensitivity follows linkability, measured: the absence of a test is
itself health data.

### 2. What each answer reveals, against its tier's limit

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/leakage_by_experiment-dark.svg">
  <img alt="Dot plot of g-leakage for 17 twin answers with each tier's limit. Exact diagnosis, exact diabetes status and bucketed medication count exceed the Tier 2 limit; the rest pass on average." src="results/figures/leakage_by_experiment-light.svg">
</picture>

| Answer → target | Target tier | Held-out bits | Plug-in bits | Limit | People over limit | Verdict |
|---|---|---|---|---|---|---|
| `age_group [exact]` | 1 | 2.009 | 2.009 | 2.5 | 34% | PASS |
| `sex [exact]` | 1 | 0.989 | 0.989 | 2.5 | 0% | PASS |
| `postal_area [exact]` | 1 | 1.960 | 1.960 | 2.5 | 74% | PASS |
| `primary_diagnosis [exact]` | 2 | 1.111 | 1.111 | 0.8 | 100% | FAIL |
| `primary_diagnosis [bucketed]` | 2 | 0.430 | 0.430 | 0.8 | 100% | PASS |
| `diabetes_status [exact]` | 2 | 0.802 | 0.802 | 0.8 | 100% | FAIL |
| `medication_count [bucketed]` | 2 | 1.214 | 1.214 | 0.8 | 24% | FAIL |
| `psychosocial_risk [exact]` | 2 | 0.784 | 0.784 | 0.8 | 42% | PASS |
| `hba1c [exact] → diabetes_status` | 2 | 0.688 | 0.688 | 0.8 | 42% | PASS |
| `hba1c [noisy] → diabetes_status` | 2 | 0.593 | 0.593 | 0.8 | 42% | PASS |
| `hba1c [bucketed] → diabetes_status` | 2 | 0.718 | 0.718 | 0.8 | 42% | PASS |
| `hba1c [recorded] → diabetes_status` | 2 | 0.540 | 0.540 | 0.8 | 42% | PASS |
| `medication_count [exact] → primary_diagnosis` | 2 | 0.146 | 0.146 | 0.8 | 36% | PASS |
| `bmi [bucketed] → primary_diagnosis` | 2 | 0.000 | 0.000 | 0.8 | 27% | PASS |
| `systolic_bp [bucketed] → primary_diagnosis` | 2 | 0.000 | 0.000 | 0.8 | 7% | PASS |
| `age_group [exact] → diabetes_status` | 2 | 0.163 | 0.163 | 0.8 | 38% | PASS |
| `primary_diagnosis [exact] → psychosocial_risk` | 2 | 0.338 | 0.338 | 0.8 | 0% | PASS |

Answer modes: *exact* the recorded value, *noisy* value plus Laplace noise (b = 1 % here), *bucketed*
clinical bands (ADA for HbA1c, WHO for BMI), *recorded* only whether a value exists. Exact answers
about an attribute are calibration anchors: their leakage is log₂(1/V(π)) by construction, so they
show how hard the attribute is to guess blind. `diabetes_status [exact]` fails by 0.002 bits for
that reason. With 11,551 people, held-out and plug-in estimates agree to three decimals.

### 3. Answers that pass on average still expose individuals

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/per_person-dark.svg">
  <img alt="Three panels of bits revealed per person, most exposed first, with the cohort average and the tier limit. Postal area: 74% of people over the Tier 1 limit, up to 8.2 bits. Whether an HbA1c exists: 42% over the Tier 2 limit. Age group about diabetes status: 38% over." src="results/figures/per_person-light.svg">
</picture>

All three answers pass on average. A postal area passes at 1.96 bits, yet for the 74% of people
in smaller areas it reveals more than the Tier 1 limit, up to 8.2 bits for the rarest. An age group
reveals 0.16 bits about diabetes status on average and 1.46 bits for the 17% aged 65 and over.
Pointwise maximal leakage gives each person their own figure, which is what Line 04 asks for.

## Extension: a genomic layer

twin-llm's cohorts have no genomic data, so Tier 3 of the framework cannot be tested on them. A
synthetic cohort in this repository adds one (500 twins for the audit, 5,000 for the sweep):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="results/figures/genomic-privacy_utility-dark.svg">
  <img alt="Leakage about the genomic risk tier against the share of the polygenic score's signal kept. The average falls under the 0.3-bit Tier 3 limit at noise b = 3, with 6% of the signal left; the 95th-percentile person only at b = 8, with 1% left." src="results/figures/genomic-privacy_utility-light.svg">
</picture>

Released with Laplace noise, a person's polygenic score reveals less than the Tier 3 limit about
their genomic risk tier on average only from *b* = 3, when 94% of its signal is gone (r² = 0.058),
and for the 95th-percentile person only from *b* = 8 (r² = 0.009). Four of the four genomic answers
fail; the full table is in [`results/genomic-extension/audit.json`](results/genomic-extension/audit.json)
and the explorer. The polygenic score stands in for the genomic layer of an integrated twin; a score
from commonly studied loci alone could be argued to be Tier 2 (§4.2). Real genomic data is where the
project would go next.

## Quick start

```bash
git clone https://github.com/Zwandrej/twin-leakage-audit.git
cd twin-leakage-audit
python3.14 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && pip install --no-deps -e .
python demo.py --figures   # rebuilds results/; first run downloads twin-llm's cohorts (930 MB) into .twin-llm/
pytest                     # 24 tests, including a rebuild of the committed results
```

Reading the 10,000-person archive takes about 30 seconds on an 18-core laptop and is cached afterwards. For a
quick run without the large download: `python demo.py --dataset twin-llm-eval`. Python 3.14 is
needed to read the `.tar.zst` archives; `requirements.txt` pins the versions the committed results
were built with.

```
python demo.py --help
  --dataset {twin-llm-10k,twin-llm-eval,genomic-extension,all}   default all
  --fhir PATH           audit your own Synthea FHIR R4 data: a directory of bundles or a .tar.zst
  --seed SEED           random seed (default 42)
  --thresholds T1,T2,T3 per-tier limits in bits (default 2.5,0.8,0.3)
  --out-dir OUT_DIR     output directory (default results)
  --cache-dir CACHE_DIR where downloaded cohorts are kept (default .twin-llm)
  --figures             also draw figures and the explorer (needs matplotlib)
```

## How it measures

For each answer, the tool estimates the channel C[x, y] = P(answer y | secret x) from one
(secret, answer) pair per person, with numeric answers binned into quantiles and "no record" kept
as an answer of its own.

| Measure | Definition | Reference |
|---|---|---|
| g-leakage | log₂(V(π, C) / V(π)), identity gain: the rise in the optimal guess rate | Smith 2009; Alvim et al. 2012 |
| maximal leakage | log₂ Σ<sub>y</sub> max<sub>x</sub> C[x, y]: a bound over all priors and gain functions | Issa, Wagner & Kamath 2020 |
| pointwise maximal leakage | log₂ max<sub>x</sub> P(x \| y) / P(x), for the answer *y* each person received | Saeidian et al. 2023 |

g-leakage is reported twice. **Plug-in**: the optimal guesser fitted and scored on everyone, which is
biased upward and so conservative. **Held-out**: the same guesser scored with 5-fold cross-validation
on people it was not fitted to, an attack actually achieved and so a lower bound. **FAIL** means the
held-out attack alone exceeds the limit; **AT RISK** means only the plug-in estimate does. Each
person's pointwise maximal leakage depends only on the answer they received, so results store it as
a distribution of bits over people.

## Limitations

- twin-llm's data is synthetic. Its clinical values follow Synthea's disease modules, not clinical
  practice: people coded with diabetes, for example, have a lower latest HbA1c than prediabetic
  people. The findings are about what this reference twin's answers reveal.
- On the 37-person evaluation cohort the held-out attack often finds nothing for lack of people to
  learn from (several AT RISK verdicts); it checks the pipeline, not a population claim.
- Each answer is assessed alone. What repeated or combined answers reveal over a lifetime (privacy
  odometers, composition), which Line 04 names, is not yet measured.
- Free-text answers, which Line 04 also names, are not yet covered.
- Per-person PML is a plug-in estimate, biased upward for small groups such as rare postal areas.
- The FHIR mapping matches Synthea's display strings and counts a condition if it was ever recorded.

## Layout

```
twin_leakage_audit/
  fetch.py       download twin-llm's cohorts, check their pinned SHA-256
  data.py        Synthea FHIR R4 loader (directory or .tar.zst); synthetic genomic generator
  datasets.py    the three datasets and what is run on each
  twin.py        the twin: exact / noisy / bucketed / recorded / withheld answers
  channel.py     channel estimation from (secret, answer) pairs
  leakage.py     g-leakage, maximal leakage, pointwise maximal leakage
  adversary.py   plug-in and cross-validated optimal guesser
  governance.py  the three tiers of Zwitter (2026) §4.2 and verdicts
  audit.py       the experiments and the noise sweeps
  report.py      text report
  viz.py         figures (light and dark SVG)
  explorer.py    interactive results page
  cli.py         command line
demo.py          python demo.py --figures rebuilds results/
results/         <dataset>/audit.json and sweep.json, figures/, explorer.html
tests/           metric checks against analytic values, loader, rebuild of results/
```

## Citation

```bibtex
@software{zwitter2026twinleakage,
  author  = {Zwitter, Andrej},
  title   = {twin-leakage-audit: measuring what digital health twin answers reveal},
  year    = {2026},
  version = {0.2.0},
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

The data: [Opening-Science/twin-llm](https://github.com/Opening-Science/twin-llm), synthetic cohorts
generated with [Synthea](https://github.com/synthetichealth/synthea).

## References

- Alvim, M. S., Chatzikokolakis, K., Palamidessi, C. & Smith, G. (2012). Measuring information
  leakage using generalized gain functions. *IEEE 25th Computer Security Foundations Symposium (CSF)*,
  265–279. <https://doi.org/10.1109/CSF.2012.26>
- Feldman, V. & Zrnic, T. (2021). Individual privacy accounting via a Rényi filter. *Advances in Neural
  Information Processing Systems 34 (NeurIPS 2021)*. The per-person accounting the planned lifetime
  ledger builds on, there for differential privacy.
- Issa, I., Wagner, A. B. & Kamath, S. (2020). An operational approach to information leakage. *IEEE
  Transactions on Information Theory* 66(3), 1625–1657.
- Rocher, L., Hendrickx, J. M. & de Montjoye, Y.-A. (2019). Estimating the success of re-identifications
  in incomplete datasets using generative models. *Nature Communications* 10, 3069.
  <https://doi.org/10.1038/s41467-019-10933-3>
- Saeidian, S., Cervia, G., Oechtering, T. J. & Skoglund, M. (2023). Pointwise maximal leakage. *IEEE
  Transactions on Information Theory* 69(12), 8054–8080.
- Smith, G. (2009). On the foundations of quantitative information flow. *Foundations of Software Science
  and Computational Structures (FoSSaCS)*, LNCS 5504, 288–302.
- Zwitter, A. (2026). Bringing Data Autonomy and Digital Sovereignty to the European Health Data Space.
  *Yearbook on Data Autonomy* 1(1). University of Groningen Press.
  <https://doi.org/10.21827/yoda.2026.43868>

## Licence

Code: Apache-2.0 ([LICENSE](LICENSE)). Generated results and figures in `results/`: CC-BY-4.0
(see [REUSE.toml](REUSE.toml)). Every source file carries an SPDX tag. The twin-llm cohorts are not
redistributed here; they are downloaded from twin-llm's releases.
