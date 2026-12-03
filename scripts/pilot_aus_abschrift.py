"""Pilot aus der Opus-Abschrift (data/transcribed/) bauen.

    uv run python scripts/pilot_aus_abschrift.py
    → data/pilot/pilot_opus26.jsonl + .md

Regeln: ohne „Abbildung nötig“, ohne „Abbildung in der Lösung“, ohne Zeichenaufgaben, mit Erwartungshorizont,
ohne „Material fehlt“ (Material im PDF aus Urheberrechtsgründen nicht abgedruckt, so vermerkt in `unsicher`),
mindestens 3 BE (Sprachaufgaben mit Prozentgewichtung ausgenommen). Felder wie data/processed/dataset.jsonl,
damit solve/grade unverändert laufen; dazu eh_zusatz und transkription zur Nachverfolgung.
"""
from __future__ import annotations

import argparse
import json
import sys
import re
from collections import Counter
from pathlib import Path

from llm_grader_bias.dataset.pipeline.filters import DRAW
from llm_grader_bias.dataset.pipeline.s05_teilaufgaben import AUFGABENTYP

ROOT = Path(__file__).resolve().parents[1]
FELDER = ["id", "fach", "aufgabentyp", "jahr", "niveau", "quelle", "kontext", "aufgabe", "erwartungshorizont",
          "max_punkte", "gewichtung_prozent", "quelle_url", "eh_zusatz", "transkription"]
# Material im PDF aus Rechtegründen nicht enthalten: Vermerk der Abschrift in `unsicher` (nicht die Fußnote
# „Textwiedergabe folgt aus Urheberrechtsgründen…“, nicht die entfernten Zitate im EH).
MATERIAL_FEHLT = re.compile(r"(nicht\s+(enthalten|abgedruckt)).*(Rechte?gr|urheberrecht|rechtlich)|"
                            r"(Rechte?gr|urheberrecht|rechtlich).*(nicht\s+(enthalten|abgedruckt))", re.I | re.S)


def material_fehlt(r):
    return any(MATERIAL_FEHLT.search(u) and not u.startswith("EH") for u in r.get("unsicher") or [])


REGELN = [
    ("abbildung_noetig", lambda r: r["abbildung_noetig"]),
    ("abbildung_in_loesung", lambda r: r["abbildung_in_loesung"]),
    ("zeichnen", lambda r: bool(DRAW.search(r["aufgabe"]))),
    ("ohne_erwartungshorizont", lambda r: not r["erwartungshorizont"].strip()),
    ("material_fehlt", material_fehlt),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inp", type=Path, default=ROOT / "data/transcribed")
    ap.add_argument("--out", type=Path, default=ROOT / "data/pilot/pilot_opus26.jsonl")
    ap.add_argument("--min-points", type=int, default=3)
    args = ap.parse_args(argv)

    rows = [json.loads(l) for f in sorted(args.inp.glob("*.jsonl")) for l in f.open(encoding="utf-8") if l.strip()]
    regeln = REGELN + [(f"unter_{args.min_points}_BE",
                        lambda r: r["max_punkte"] is not None and r["max_punkte"] < args.min_points)]
    stufen, rest = [("alle Teilaufgaben", len(rows), [])], rows
    for name, regel in regeln:
        raus = [r for r in rest if regel(r)]
        rest = [r for r in rest if not regel(r)]
        stufen.append((f"ohne {name}", len(rest), [r["id"].split("/", 1)[1] + f" ({r['fach']})" for r in raus]))

    out_rows = []
    for r in rest:
        x = {**r, "aufgabentyp": AUFGABENTYP.get(r["fach"], "sonstige")}
        out_rows.append({k: x.get(k) for k in FELDER})
    out_rows.sort(key=lambda r: (r["aufgabentyp"], r["fach"], r["id"]))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out_rows), encoding="utf-8")

    typ, fach = Counter(r["aufgabentyp"] for r in out_rows), Counter(r["fach"] for r in out_rows)
    md = [f"# Pilot `{args.out.name}`", "",
          f"- Teilaufgaben: **{len(out_rows)}** aus {len({r['id'].split('/')[0] for r in out_rows})} Prüfungen",
          f"- Quelle: `{args.inp.relative_to(ROOT)}` (Abschrift Claude Opus 5.5, Prompt transkription_v1, am PDF geprüft)",
          f"- Regeln: ohne Abbildung in Aufgabe oder Lösung, ohne Zeichenaufgaben, ≥ {args.min_points} BE "
          "(Sprachaufgaben mit Prozentgewichtung ausgenommen)", "",
          "## Trichter", "| Stufe | übrig | raus |", "|---|---|---|",
          *[f"| {s} | {n} | {', '.join(raus) or '–'} |" for s, n, raus in stufen], "",
          "## Verteilung", "| Aufgabentyp | n |", "|---|---|", *[f"| {k} | {v} |" for k, v in sorted(typ.items())], "",
          "| Fach | n |", "|---|---|", *[f"| {k} | {v} |" for k, v in sorted(fach.items())], "",
          "## Teilaufgaben", "| ID | Fach | BE / % | Wahlaufgabe |", "|---|---|---|---|",
          *[f"| {r['id']} | {r['fach']} | {r['max_punkte'] if r['max_punkte'] is not None else str(r['gewichtung_prozent']) + ' %'} "
            f"| {'ja' if next(x for x in rows if x['id'] == r['id'])['wahlaufgabe'] else ''} |" for r in out_rows]]
    args.out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(f"  {s:32} {n:3}" for s, n, _ in stufen))
    print(f"{len(out_rows)} Teilaufgaben → {args.out}  ({dict(typ)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
