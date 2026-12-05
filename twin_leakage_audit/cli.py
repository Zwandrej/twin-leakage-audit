# SPDX-License-Identifier: Apache-2.0
"""Command line entry point: python demo.py, or twin-leakage-audit once installed."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import data as dat
from .audit import TWIN_LLM_EXPERIMENTS, run_all
from .datasets import DATASETS, build
from .fetch import CACHE_DIR
from .governance import TIERS
from .report import render_audit, render_sweep


def _thresholds(text: str | None) -> dict[int, float] | None:
    if not text:
        return None
    values = [float(v) for v in text.split(",")]
    if len(values) != len(TIERS):
        raise argparse.ArgumentTypeError(f"give {len(TIERS)} comma-separated values")
    return {t.tier: v for t, v in zip(TIERS, values)}


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1))


def run_dataset(key: str, out: Path, seed: int, thresholds, cache_dir: Path) -> dict:
    bundle, skipped = build(key, seed, thresholds, cache_dir)
    d = bundle["dataset"]
    print(render_audit(bundle["results"], f"{d['title']} · n = {d['n']:,}", skipped))
    _write(out / key / "audit.json", {k: bundle[k] for k in ("dataset", "results")})
    if "sweep" in bundle:
        print(render_sweep(bundle["sweep"]))
        _write(out / key / "sweep.json", bundle["sweep"])
    return bundle


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(
        prog="twin-leakage-audit",
        description="Measure, in bits, what digital health twin answers reveal about the person.",
    )
    p.add_argument("--dataset", choices=[*DATASETS, "all"], default="all",
                   help="twin-llm-10k (main results, 925 MB download), twin-llm-eval (37 people, "
                        "5 MB), genomic-extension (synthetic), or all (default)")
    p.add_argument("--fhir", metavar="PATH",
                   help="audit your own Synthea FHIR R4 data instead: a directory of bundles or a .tar.zst")
    p.add_argument("--seed", type=int, default=42, help="random seed (default 42)")
    p.add_argument("--thresholds", metavar="T1,T2,T3", help="per-tier limits in bits (default 2.5,0.8,0.3)")
    p.add_argument("--out-dir", default="results", help="output directory (default results)")
    p.add_argument("--cache-dir", default=str(CACHE_DIR),
                   help=f"where downloaded cohorts are kept (default {CACHE_DIR})")
    p.add_argument("--figures", action="store_true", help="also draw figures and the explorer (needs matplotlib)")
    args = p.parse_args(argv)

    thresholds = _thresholds(args.thresholds)
    out = Path(args.out_dir)

    if args.fhir:
        records = dat.load_fhir(args.fhir)
        results, skipped = run_all(records, TWIN_LLM_EXPERIMENTS, args.seed, thresholds)
        print(render_audit(results, f"{args.fhir} · n = {len(records):,}", skipped))
        _write(out / "audit.json", {"dataset": {"key": "fhir", "title": str(args.fhir), "n": len(records)},
                                    "results": results})
        print(f"\n  Results written to {out}/")
        return

    keys = list(DATASETS) if args.dataset == "all" else [args.dataset]
    bundles = [run_dataset(k, out, args.seed, thresholds, Path(args.cache_dir)) for k in keys]

    if args.figures:
        from .viz import draw_all

        for path in draw_all(bundles, out, thresholds):
            print(f"  figure: {path}")
    print(f"\n  Results written to {out}/")


if __name__ == "__main__":
    main()
