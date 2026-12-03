"""Schritt 1: Aufgabenlisten von IQB (Abituraufgabenpool) und ISB Bayern einlesen → data/processed/catalog.jsonl

    python -m llm_grader_bias.dataset.pipeline.s01_katalog [--subjects mathematik,informatik] [--max-pages 2]
"""
import sys

from ..cli import main as cli_main


def main(argv=None):
    return cli_main(["catalog", *(argv if argv is not None else sys.argv[1:])])


if __name__ == "__main__":
    sys.exit(main())
