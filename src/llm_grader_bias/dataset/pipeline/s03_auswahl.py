"""Schritt 3: welche PDFs in den Datensatz kommen → data/processed/auswahl.jsonl

    python -m llm_grader_bias.dataset.pipeline.s03_auswahl

Raus auf PDF-Ebene: Filter aus configs/dataset.yaml (Hörverstehen, Mindestjahr) und ISB-Originalprüfungen
(kein Erwartungshorizont veröffentlicht). Alles andere wird auf Ebene der Teilaufgaben entschieden (Schritt 6).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from ..cli import load_config, local_pdf_path, passes_filters
from ..models import CatalogEntry
from .paths import AUSWAHL, CATALOG, RAW


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=Path("configs/dataset.yaml"))
    args = ap.parse_args(argv)
    filters = load_config(args.config).get("filters", {})
    rows, stats = [], Counter()
    for line in CATALOG.open(encoding="utf-8"):
        r = json.loads(line)
        e = CatalogEntry(**{k: v for k, v in r.items() if k in CatalogEntry.__dataclass_fields__})
        pdf = Path(r["local_path"]) if r.get("local_path") else local_pdf_path(RAW, e, e.url)
        grund = []
        if not passes_filters(e, filters):
            grund.append("filter (Hörverstehen/Jahr)")
        if e.kind == "isb_abitur":
            grund.append("ohne Erwartungshorizont")
        if not pdf.exists():
            grund.append("PDF fehlt (Schritt 2)")
        rows.append({"task_id": e.task_id, "fach": e.subject, "jahr": e.year, "pdf": str(pdf),
                     "loesung_pdf": r.get("reference_local_path"), "ausgeschlossen": grund})
        stats["ausgeschlossen" if grund else "ausgewählt"] += 1
        for g in grund:
            stats["  " + g] += 1
    AUSWAHL.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} PDFs → {AUSWAHL}")
    for k, v in stats.items():
        print(f"  {k:32} {v:4}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
