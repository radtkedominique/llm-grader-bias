"""Schritt 2: PDFs laden (1 Anfrage/s, Cache, bereits geladene werden übersprungen) → data/raw/<quelle>/<fach>/

    python -m llm_grader_bias.dataset.pipeline.s02_download
"""
import sys

from ..cli import main as cli_main


def main(argv=None):
    return cli_main(["download", *(argv if argv is not None else sys.argv[1:])])


if __name__ == "__main__":
    sys.exit(main())
