"""Nächsten Chunk für die Opus-Abschrift (Prompt v1) vorbereiten.

    uv run python scripts/transkription_chunk.py            # 10 PDFs
    uv run python scripts/transkription_chunk.py --n 5
    uv run python scripts/transkription_chunk.py --max-fach mathematik=10,englisch=8

Nimmt PDFs ab 2024 (+ ISB Informatik) aus data/processed/auswahl.jsonl, die noch keine Datei in data/transcribed/
haben – zuerst Reste aus früheren Chunks, dann in der Reihenfolge der Fächer unten – und schreibt docs/transkription_chunks/chunk_NN.md.
Fokus (Stand 25.11.): Sprache und Informatik, Mathe begrenzt; Physik/Chemie/Biologie/Deutsch sind ausgelassen
(`--ohne`). Literarisches Schreiben (Englisch/Französisch, task_id mit „literarisch“ ohne „nicht“ davor) ist ausgelassen:
der Primärtext fehlt im PDF aus Rechtegründen (`--ohne-muster` als Regex, mit leerem Wert wieder einschließen). `--max-fach fach=N` begrenzt die Gesamtzahl abgeschriebener PDFs je Fach (bereits fertige zählen mit).
Ein Chunk = eine Chat-Sitzung: „Lies docs/transkription_chunks/chunk_NN.md und führe es aus.“
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REIHENFOLGE = ["englisch", "franzoesisch", "informatik", "mathematik", "physik", "chemie", "biologie", "deutsch"]
MAX_FACH = "mathematik=15"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--ab-jahr", type=int, default=2024)
    ap.add_argument("--ohne", default="deutsch,physik,chemie,biologie", help="Fächer auslassen, kommagetrennt")
    ap.add_argument("--ohne-muster", default=r"schreiben.*(?<!nicht)(?<!nicht_)literarisch|schreibenliterarisch",
                    help="task_ids auslassen, auf die dieser Regex passt")
    ap.add_argument("--max-fach", default=MAX_FACH,
                    help="Obergrenze abgeschriebener PDFs je Fach inkl. bereits fertiger, z. B. mathematik=15")
    args = ap.parse_args(argv)
    ohne = set(filter(None, args.ohne.split(",")))
    muster = re.compile(args.ohne_muster) if args.ohne_muster else None
    fertig = {p.stem for p in (ROOT / "data/transcribed").glob("*.jsonl")}
    ordner = ROOT / "docs/transkription_chunks"
    ordner.mkdir(parents=True, exist_ok=True)
    # In Chunks eingeplant: noch offener Chunk → nicht erneut einplanen; abgeschlossener Chunk (Zusammenfassung
    # „Chunk NN“ in _log.md) mit fehlender Datei → als Rest zuerst wieder einplanen.
    log = (ROOT / "data/transcribed/_log.md")
    log = log.read_text(encoding="utf-8") if log.exists() else ""
    eingeplant, reste = set(), set()
    for alt in sorted(ordner.glob("chunk_*.md")):
        ids = {z.split("|")[1].strip() for z in alt.read_text(encoding="utf-8").splitlines()
               if z.startswith("| ") and "_" in z.split("|")[1]}
        nr = alt.stem.split("_")[1]
        (reste if f"Chunk {nr}" in log else eingeplant).update(ids - fertig)
    reste -= eingeplant          # steht schon in einem offenen Chunk
    rows = [json.loads(l) for l in (ROOT / "data/processed/auswahl.jsonl").open(encoding="utf-8")]
    kandidaten = [r for r in rows if not r["ausgeschlossen"] and r["fach"] not in ohne
                  and ((r.get("jahr") or 0) >= args.ab_jahr or r["task_id"].startswith("isb_informatik_illupa"))
                  and not (muster and muster.search(r["task_id"]))
                  and r["task_id"] not in fertig and r["task_id"] not in eingeplant]
    grenzen = {k: int(v) for k, v in (e.split("=") for e in args.max_fach.split(",") if "=" in e)}
    fach_von = {r["task_id"]: r["fach"] for r in rows}
    belegt = {}
    for t in fertig:
        belegt[fach_von.get(t)] = belegt.get(fach_von.get(t), 0) + 1
    kandidaten.sort(key=lambda r: (r["task_id"] not in reste,
                                   REIHENFOLGE.index(r["fach"]) if r["fach"] in REIHENFOLGE else 99,
                                   -(r.get("jahr") or 0), r["task_id"]))
    chunk = []
    for r in kandidaten:
        f = r["fach"]
        if f in grenzen and belegt.get(f, 0) >= grenzen[f]:
            continue
        chunk.append(r)
        belegt[f] = belegt.get(f, 0) + 1
        if len(chunk) >= args.n:
            break
    if not chunk:
        print("Nichts mehr offen.")
        return 0
    nr = len(list(ordner.glob("chunk_*.md"))) + 1
    ziel = ordner / f"chunk_{nr:02d}.md"
    zeilen = [f"| {r['task_id']} | {r['pdf']}" + (f" + {r['loesung_pdf']} (Lösungen)" if r.get("loesung_pdf") else "") + " |"
              for r in chunk]
    ziel.write_text("\n".join([
        f"# Abschrift Chunk {nr:02d} ({len(chunk)} PDFs)", "",
        "Arbeite nach `docs/transkription_prompt_v1.md` (Eingabe, Vorgehen je PDF, Schema, Abschreibregeln, "
        "Qualitätskontrolle). Den Abschnitt „Umfang“ dort ignorierst du – bearbeite NUR die PDFs dieser Liste, "
        "in dieser Reihenfolge, und halte danach an.", "",
        "- Pro PDF sofort `data/transcribed/<task_id>.jsonl` schreiben, bevor du das nächste beginnst.",
        "- Existiert die Datei schon: überspringen.",
        f"- Am Ende in `data/transcribed/_log.md` eine Zeile pro PDF und eine Zusammenfassung „Chunk {nr:02d}“.", "",
        "| task_id | PDF |", "|---|---|", *zeilen, ""]), encoding="utf-8")
    print(f"{ziel.relative_to(ROOT)}: {len(chunk)} PDFs ({', '.join(sorted({r['fach'] for r in chunk}))}); "
          f"danach noch {len(kandidaten) - len(chunk)} offen (vor Fach-Obergrenzen)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
