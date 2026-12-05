#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""
Rebuild the main results:  python demo.py --figures
Run on Synthea FHIR data:  python demo.py --fhir path/to/fhir/ --out-dir results-fhir
"""

from twin_leakage_audit.cli import main

if __name__ == "__main__":
    main()
