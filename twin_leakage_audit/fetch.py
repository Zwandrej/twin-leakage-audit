# SPDX-License-Identifier: Apache-2.0
"""
Download the twin-llm synthetic cohorts and check them against their pinned SHA-256.

twin-llm (https://github.com/Opening-Science/twin-llm) is the reference health
twin of the Open Science Foundation call. It publishes two Synthea v4 cohorts,
generated with seed 42 and reference date 2026-01-01, as GitHub release assets.
Nothing is unpacked to disk: the loader reads the bundles from the archive.
"""

from __future__ import annotations

import hashlib
import sys
import urllib.request
from dataclasses import dataclass
from pathlib import Path

RELEASES = "https://github.com/Opening-Science/twin-llm/releases/download"
CACHE_DIR = Path(".twin-llm")


@dataclass(frozen=True)
class Cohort:
    key: str
    cohort_id: str
    title: str
    release: str
    filename: str
    sha256: str
    size: int

    @property
    def url(self) -> str:
        return f"{RELEASES}/{self.release}/{self.filename}"


COHORTS = {
    c.key: c
    for c in (
        Cohort(
            "twin-llm-10k",
            "synthea-v4-seed42-10k",
            "twin-llm cohort, 10,000 people",
            "cohort-synthea-v4-seed42-10k",
            "synthea-v4-seed42-10k-fhir.tar.zst",
            "dc906bc6abd809b4590952920beb3198ae5bb46eef5cf824bc72c9325934e024",
            925_850_184,
        ),
        Cohort(
            "twin-llm-eval",
            "synthea-v4-seed42",
            "twin-llm evaluation cohort, 37 people",
            "eval-cohort-v1",
            "eval-cohort-synthea-v4-seed42-20260101.tar.zst",
            "45d84cad9882f9fe7365f42b7bc64b6cedcc6665a412c88a8e56e612712c2b14",
            4_911_581,
        ),
    )
}


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def fetch(key: str, cache_dir: Path = CACHE_DIR, quiet: bool = False) -> Path:
    """Return the local path of a cohort archive, downloading it if needed."""
    cohort = COHORTS[key]
    target = Path(cache_dir) / "downloads" / cohort.filename
    if target.exists() and target.stat().st_size == cohort.size:
        if sha256_of(target) == cohort.sha256:
            return target
    target.parent.mkdir(parents=True, exist_ok=True)

    part = target.with_suffix(target.suffix + ".part")
    if not quiet:
        print(f"  downloading {cohort.filename} ({cohort.size / 1e6:,.0f} MB) from twin-llm", file=sys.stderr)
    with urllib.request.urlopen(cohort.url) as resp, part.open("wb") as out:
        done = 0
        for block in iter(lambda: resp.read(1 << 20), b""):
            out.write(block)
            done += len(block)
            if not quiet and cohort.size > 50_000_000 and done % (100 << 20) < (1 << 20):
                print(f"    {done / cohort.size:4.0%}", file=sys.stderr)

    digest = sha256_of(part)
    if digest != cohort.sha256:
        part.unlink()
        raise RuntimeError(f"{cohort.filename}: SHA-256 {digest} is not the pinned {cohort.sha256}")
    part.replace(target)
    return target
