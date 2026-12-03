"""Schritt 7: nutzbare Teilaufgaben exportieren + Trichter → data/processed/dataset.jsonl, dataset.md

    python -m llm_grader_bias.dataset.pipeline.s07_export

Trichter: Die Regeln werden in der Reihenfolge von filters.REGELN (+ dublette) angewandt; jede Stufe zählt,
was nach ihr noch übrig ist. dataset.jsonl hat dieselben Felder wie bisher (für pilot/solve/grade).
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from .filters import REGELN
from .paths import DATASET, DATASET_MD, FULL

FELDER = {
    "id": "eindeutige ID der Teilaufgabe",
    "fach": "deutsch, englisch, franzoesisch, mathematik, physik, chemie, biologie, informatik",
    "aufgabentyp": "sprache, mint, informatik (für RQ4)",
    "jahr": "Prüfungsjahr, null = Beispielaufgabe",
    "niveau": "grundlegend, erhoeht",
    "quelle": "iqb, isb",
    "kontext": "Einleitung und Material (Texte, Daten), die zum Lösen nötig sind",
    "aufgabe": "eigentliche Aufgabenstellung der Teilaufgabe",
    "erwartungshorizont": "offizielle Musterlösung zu dieser Teilaufgabe",
    "max_punkte": "Bewertungseinheiten (BE); null bei Sprachaufgaben mit Prozentgewichtung",
    "gewichtung_prozent": "Gewichtung in Prozent (Sprachen), sonst null",
    "quelle_url": "Original-PDF",
}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inp", type=Path, default=FULL)
    ap.add_argument("--out", type=Path, default=DATASET)
    ap.add_argument("--md", type=Path, default=DATASET_MD)
    args = ap.parse_args(argv)
    rows = [json.loads(l) for l in args.inp.open(encoding="utf-8")]
    stufen, rest = [("Teilaufgaben (alle)", len(rows))], rows
    for name in [n for n, _ in REGELN] + ["dublette"]:
        rest = [r for r in rest if name not in r["markierungen"]]
        stufen.append((f"ohne {name}", len(rest)))
    ok = sorted((r for r in rows if r["nutzbar"]), key=lambda r: (r["aufgabentyp"], r["fach"], r["jahr"] or 0, r["id"]))
    args.out.write_text("".join(json.dumps({k: r.get(k) for k in FELDER}, ensure_ascii=False) + "\n" for r in ok),
                        encoding="utf-8")
    by_fach = Counter(r["fach"] for r in ok)
    md = ["# Datensatz `dataset.jsonl`", "", f"- Nutzbare Teilaufgaben: **{len(ok)}** von {len(rows)}",
          "- Nur für Forschungszwecke. Nicht weiterveröffentlichen (Urheberrecht IQB / ISB Bayern).", "",
          "## Trichter", "| Stufe | übrig |", "|---|---|", *[f"| {s} | {n} |" for s, n in stufen], "",
          "## Nach Fach", "| Fach | Teilaufgaben |", "|---|---|", *[f"| {k} | {v} |" for k, v in sorted(by_fach.items())], "",
          "## Felder", "| Feld | Inhalt |", "|---|---|", *[f"| `{k}` | {v} |" for k, v in FELDER.items()]]
    args.md.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(f"  {s:40} {n:5}" for s, n in stufen))
    print(f"{len(ok)} nutzbar → {args.out}, Übersicht {args.md}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
