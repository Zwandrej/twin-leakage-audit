# SPDX-License-Identifier: Apache-2.0
"""Plain-text reports."""

from __future__ import annotations

import textwrap

from .governance import TIERS

W = 96


def render_audit(results: list[dict], header: str, skipped: list | None = None) -> str:
    out = ["=" * W, f"  TWIN LEAKAGE AUDIT  ·  {header}", "=" * W]
    out.append(
        f"  {'answer -> target':<46}{'tier':>4}{'held-out':>10}{'plug-in':>9}"
        f"{'limit':>7}{'PML p95':>9}{'over':>7}  verdict"
    )
    out.append("  " + "-" * (W - 2))
    for r in results:
        out.append(
            f"  {r['label']:<46}{r['target_tier']:>4}{r['g_leakage_heldout_bits']:>10.3f}"
            f"{r['g_leakage_plugin_bits']:>9.3f}{r['threshold_bits']:>7.2f}"
            f"{r['pml_p95_bits']:>9.3f}{r['share_over_limit']:>7.0%}  {r['verdict']}"
        )
    for exp in skipped or []:
        out.append(f"  {exp.label:<46}  skipped: column not in this dataset")

    out.append("")
    out.append("  Bits of g-leakage about the target. held-out: an attack achieved on unseen people")
    out.append("  (lower bound). plug-in: conservative estimate. PML p95: pointwise maximal leakage")
    out.append("  of the answer the 95th-percentile person received. over: share of people whose")
    out.append("  own answer revealed more than the limit.")
    out.append("  FAIL = held-out exceeds the limit; AT RISK = only plug-in does; PASS = neither.")
    out.append("  Limits are illustrative policy parameters, not taken from the paper.")
    out.append("")
    out.append("  Tier conditions (Zwitter 2026, §4.2):")
    for t in TIERS:
        body = textwrap.wrap(t.condition, W - 8)
        out.append(f"    Tier {t.tier} · {t.name}")
        out.extend(f"      {line}" for line in body)

    counts = {v: sum(r["verdict"] == v for r in results) for v in ("PASS", "AT RISK", "FAIL")}
    out.append("=" * W)
    out.append("  SUMMARY  " + " · ".join(f"{n} {v}" for v, n in counts.items()))
    out.append("=" * W)
    return "\n".join(out)


def render_sweep(rows: list[dict], threshold: float) -> str:
    out = ["", f"  NOISE SWEEP · genomic score released with Laplace(b) noise -> genomic risk tier"]
    out.append(f"  {'b':>6}{'utility r²':>12}{'held-out bits':>15}{'plug-in bits':>14}")
    for r in rows:
        out.append(
            f"  {r['noise_scale']:>6.2f}{r['utility_r2']:>12.3f}"
            f"{r['g_leakage_heldout_bits']:>15.3f}{r['g_leakage_plugin_bits']:>14.3f}"
        )
    for key, name in (("g_leakage_heldout_bits", "held-out"), ("g_leakage_plugin_bits", "plug-in")):
        ok = [r for r in rows if r[key] <= threshold]
        if ok:
            out.append(
                f"  Smallest b with {name} leakage <= {threshold:.2f} bits: b = {ok[0]['noise_scale']:.2f}, "
                f"utility r² = {ok[0]['utility_r2']:.3f}"
            )
        else:
            out.append(f"  No tested b brings {name} leakage under {threshold:.2f} bits")
    return "\n".join(out)
