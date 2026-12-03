"""Schritt 4: Parser (PDF-Layout) → data/processed/subtasks.jsonl

Je Teilaufgabe: ID, BE/Gewichtung, Zuordnung Aufgabe ↔ Erwartungshorizont (split_confidence), Einleitung,
Material und Code mit wiederhergestellter Einrückung. Hörverstehen wird hier schon übersprungen.

    python -m llm_grader_bias.dataset.pipeline.s04_struktur
"""
import sys

from ..cli import main as cli_main


def main(argv=None):
    rc = cli_main(["extract", *(argv if argv is not None else sys.argv[1:])])
    return rc or cli_main(["report"])


if __name__ == "__main__":
    sys.exit(main())
