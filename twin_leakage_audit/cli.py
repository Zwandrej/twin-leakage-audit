# SPDX-License-Identifier: Apache-2.0
"""Command line entry point: python demo.py, or twin-leakage-audit once installed."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data as dat
from .audit import noise_sweep, run_all
from .governance import TIERS
from .report import render_audit, render_sweep


def _thresholds(text: str | None) -> dict[int, float] | None:
    if not text:
        return None
    values = [float(v) for v in text.split(",")]
    if len(values) != len(TIERS):
        raise argparse.ArgumentTypeError(f"give {len(TIERS)} comma-separated values")
    return {t.tier: v for t, v in zip(TIERS, values)}


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(
        prog="twin-leakage-audit",
        description="Measure what digital health twin answers reveal, in bits.",
    )
    p.add_argument("--fhir", metavar="DIR", help="directory of Synthea FHIR R4 bundles")
    p.add_argument("--n", type=int, default=500, help="synthetic cohort size (default 500)")
    p.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    p.add_argument("--noise", type=float, default=0.3, help="Laplace scale b for noisy answers (default 0.3)")
    p.add_argument("--thresholds", metavar="T1,T2,T3", help="per-tier limits in bits (default 2.5,0.8,0.3)")
    p.add_argument("--out-dir", default="results", help="output directory (default results)")
    p.add_argument("--figures", action="store_true", help="also draw figures and the explorer (needs matplotlib)")
    args = p.parse_args(argv)

    thresholds = _thresholds(args.thresholds)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    if args.fhir:
        records = dat.load_fhir_dir(args.fhir)
        header = f"n={len(records)} · Synthea FHIR · {args.fhir}"
    else:
        records = dat.generate_synthetic_twins(n=args.n, seed=args.seed)
        header = f"n={len(records)} synthetic · seed {args.seed} · noise b={args.noise}"

    results, skipped = run_all(records, noise_scale=args.noise, seed=args.seed, thresholds=thresholds)
    print(render_audit(results, header, skipped))
    (out / "audit.json").write_text(json.dumps(results, indent=1))

    sweep = None
    if not args.fhir:
        t3 = (thresholds or {}).get(3, TIERS[2].threshold_bits)
        sweep = noise_sweep(seed=args.seed)
        print(render_sweep(sweep, t3))
        (out / "sweep.json").write_text(json.dumps(sweep, indent=1))

    if args.figures:
        from .viz import draw_all

        for path in draw_all(results, sweep, out / "figures", thresholds):
            print(f"  figure: {path}")
    print(f"\n  Results written to {out}/")


if __name__ == "__main__":
    main()
