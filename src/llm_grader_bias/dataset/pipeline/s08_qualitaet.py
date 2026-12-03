"""Schritt 8: Qualitätskontrolle → results/datenqualitaet/ (Befunde) und results/datensatz/ (Kennzahlen, Grafiken)

    python -m llm_grader_bias.dataset.pipeline.s08_qualitaet
"""
import subprocess
import sys


def main(argv=None):
    rc = subprocess.run([sys.executable, "scripts/audit_dataset.py"]).returncode
    from ...analysis import descriptive
    return rc or descriptive.main([])


if __name__ == "__main__":
    sys.exit(main())
