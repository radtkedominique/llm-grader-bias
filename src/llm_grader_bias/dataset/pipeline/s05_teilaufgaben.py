"""Schritt 5: Teilaufgaben in einheitlicher Form → data/processed/teilaufgaben.jsonl

    python -m llm_grader_bias.dataset.pipeline.s05_teilaufgaben

- Text bereinigen (clean.py): Silbentrennung, Fußnote „verwendete Abkürzungen“, eindeutige Symbolzeichen.
- Kontext in Einleitung und Material trennen (für die Filterregeln in Schritt 6).
- Nur Teilaufgaben aus PDFs, die Schritt 3 ausgewählt hat.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from ..clean import clean
from .paths import AUSWAHL, CATALOG, STRUKTUR, TEILAUFGABEN

MATERIAL_MARK = "=== Material ==="

# Aufgabentyp für RQ4
AUFGABENTYP = {
    "deutsch": "sprache", "englisch": "sprache", "franzoesisch": "sprache",
    "mathematik": "mint", "physik": "mint", "chemie": "mint", "biologie": "mint",
    "informatik": "informatik",
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--struktur", type=Path, default=STRUKTUR)
    ap.add_argument("--out", type=Path, default=TEILAUFGABEN)
    args = ap.parse_args(argv)
    cat = {json.loads(l)["task_id"]: json.loads(l) for l in CATALOG.open(encoding="utf-8")}
    ok = {json.loads(l)["task_id"] for l in AUSWAHL.open(encoding="utf-8") if not json.loads(l)["ausgeschlossen"]}
    rows = []
    for line in args.struktur.open(encoding="utf-8"):
        s = json.loads(line)
        if s["task_id"] not in ok:
            continue
        fach = s["subject"]
        einl, _, mat = (s["context_text"] or "").partition(MATERIAL_MARK)
        einl, mat = clean(einl.strip(), fach) or "", clean(mat.strip(), fach) or ""
        c = cat.get(s["task_id"], {})
        rows.append({
            "id": s["subtask_id"], "task_id": s["task_id"], "fach": fach,
            "aufgabentyp": AUFGABENTYP.get(fach, "sonstige"), "jahr": s["year"], "niveau": s["niveau"],
            "quelle": c.get("source"), "quelle_url": c.get("url"),
            "einleitung": einl, "material": mat,
            "kontext": (einl + (f"\n\n{MATERIAL_MARK}\n{mat}" if mat else "")).strip(),
            "aufgabe": clean(s["prompt_text"], fach) or "",
            "erwartungshorizont": clean(s["reference_text"], fach) or "",
            "max_punkte": s["be"], "gewichtung_prozent": s.get("gewichtung"),
            "split_confidence": s["split_confidence"], "split_notes": s.get("split_notes", []),
        })
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} Teilaufgaben → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
