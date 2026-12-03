"""Mehrere Schritte nacheinander: python -m llm_grader_bias.dataset.pipeline <von> [<bis>]"""
import importlib
import sys

SCHRITTE = {1: "s01_katalog", 2: "s02_download", 3: "s03_auswahl", 4: "s04_struktur", 5: "s05_teilaufgaben",
            6: "s06_markieren", 7: "s07_export", 8: "s08_qualitaet", 9: "s09_studienauswahl"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    von = int(argv[0]) if argv else 4
    bis = int(argv[1]) if len(argv) > 1 else von
    for n in range(von, bis + 1):
        print(f"== Schritt {n}: {SCHRITTE[n]}")
        rc = importlib.import_module(f"{__package__}.{SCHRITTE[n]}").main([])
        if rc:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
