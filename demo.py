#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""
Rebuild all results:       python demo.py --figures
  downloads twin-llm's cohorts (925 MB + 5 MB) into .twin-llm/ on first run, checks their SHA-256
Quick run, 37 people:      python demo.py --dataset twin-llm-eval
Your own Synthea data:     python demo.py --fhir path/to/fhir/ --out-dir results-fhir
"""

from twin_leakage_audit.cli import main

if __name__ == "__main__":
    main()
