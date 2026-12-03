"""Schritt 9: Auswahl für die Studie (Jahr, Mindest-BE, Quoten je Aufgabentyp) → data/pilot/pilot.jsonl

    python -m llm_grader_bias.dataset.pipeline.s09_studienauswahl [--config configs/pilot.yaml]
"""
import sys

from ...pilot import main as pilot_main


def main(argv=None):
    return pilot_main(argv if argv is not None else sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())
