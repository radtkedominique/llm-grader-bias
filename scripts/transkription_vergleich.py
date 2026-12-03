"""LLM-Abschrift mit der Opus-Referenz vergleichen.

    uv run python scripts/transkription_vergleich.py                    # alle Modelle unter data/transcribed_test/
    uv run python scripts/transkription_vergleich.py --modelle nova2lite

Vergleicht pro Teilaufgabe (IDs der Referenz):
  - gefunden          Teilaufgabe mit gleicher ID vorhanden („-gesamt“ = Aufgabe ohne Teilaufgaben)
  - Ähnlichkeit       Wortlaut von aufgabe / erwartungshorizont / kontext (0–1, Leerraum und Marker normalisiert)
  - Zahlen EH         Anteil der Zahlen aus dem Referenz-EH, die im Modell-EH vorkommen
  - Formeln EH        Ähnlichkeit aller $…$-Formeln im EH (ohne Leerzeichen)
  - BE, Abbildung     gleiche BE / gleiche Markierung abbildung_noetig
Ausgabe: results/transkription_vergleich/vergleich.md und teilaufgaben.csv
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from statistics import mean

import yaml

ROOT = Path(__file__).resolve().parents[1]
ZAHL = re.compile(r"\d+")
FORMEL = re.compile(r"\$\$?(.+?)\$\$?", re.S)
MARKER = re.compile(r"\[(Z\.|BE:?)\s*\d+\]\s?|\[unsicher:[^\]]*\]")


def lesen(p: Path) -> dict[str, dict]:
    if not p.exists():
        return {}
    rows = [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()]
    return {kurz_id(r["id"]): r for r in rows}


def kurz_id(i: str) -> str:
    i = i.split("/", 1)[-1]
    return re.sub(r"-gesamt$", "", i)


def norm(t: str | None) -> str:
    t = MARKER.sub("", t or "")
    t = re.sub(r"[*_]{1,2}(\S[^*_]*?)[*_]{1,2}", r"\1", t)       # Markdown-Hervorhebung
    return re.sub(r"\s+", " ", t).strip()


def aehnlich(a: str, b: str) -> float:
    a, b = norm(a), norm(b)
    if not a and not b:
        return 1.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def zahlen_recall(ref: str, ist: str) -> float | None:
    soll = Counter(ZAHL.findall(norm(ref)))
    if not soll:
        return None
    return 1 - sum((soll - Counter(ZAHL.findall(norm(ist)))).values()) / sum(soll.values())


def formeln(t: str) -> str:
    return " ".join(re.sub(r"\s+", "", f) for f in FORMEL.findall(t or ""))


def formel_aehnlich(ref: str, ist: str) -> float | None:
    a, b = formeln(ref), formeln(ist)
    if not a:
        return None
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def kosten(ordner: Path) -> tuple[float, int, int]:
    p = ordner / "_aufrufe.csv"
    if not p.exists():
        return 0.0, 0, 0
    rows = list(csv.DictReader(p.open(encoding="utf-8")))
    return (sum(float(r["kosten_usd"]) for r in rows), sum(int(r["input_tokens"] or 0) for r in rows),
            sum(int(r["output_tokens"] or 0) for r in rows))


def fmt(x) -> str:
    return "–" if x is None else f"{x:.2f}"


def mittel(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return mean(xs) if xs else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", type=Path, default=ROOT / "configs/transkription.yaml")
    ap.add_argument("--modelle", help="kommagetrennt (Standard: alle Unterordner der Ausgabe)")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    ref_dir, test_dir = ROOT / cfg["referenz"], ROOT / cfg["ausgabe"]
    modelle = args.modelle.split(",") if args.modelle else sorted(p.name for p in test_dir.iterdir() if p.is_dir()) \
        if test_dir.exists() else []
    if not modelle:
        print(f"Keine Modellausgaben unter {test_dir} – erst scripts/transkribieren.py laufen lassen.")
        return 1

    zeilen, zusammenfassung, pro_task = [], [], []
    for mod in modelle:
        for tid in cfg["testfaelle"]:
            ref, ist = lesen(ref_dir / f"{tid}.jsonl"), lesen(test_dir / mod / f"{tid}.jsonl")
            for sid, r in ref.items():
                x = ist.get(sid)
                zeilen.append({
                    "modell": mod, "task_id": tid, "teilaufgabe": sid, "gefunden": x is not None,
                    "aehnlich_aufgabe": aehnlich(r["aufgabe"], x["aufgabe"]) if x else None,
                    "aehnlich_eh": aehnlich(r["erwartungshorizont"], x["erwartungshorizont"]) if x else None,
                    "aehnlich_kontext": aehnlich(r["kontext"], x["kontext"]) if x else None,
                    "zahlen_eh": zahlen_recall(r["erwartungshorizont"], x["erwartungshorizont"]) if x else None,
                    "formeln_eh": formel_aehnlich(r["erwartungshorizont"], x["erwartungshorizont"]) if x else None,
                    "be_gleich": (r["max_punkte"] == x["max_punkte"]) if x else None,
                    "abbildung_gleich": (r["abbildung_noetig"] == x["abbildung_noetig"]) if x else None,
                })
            rows = [z for z in zeilen if z["modell"] == mod and z["task_id"] == tid]
            extra = sorted(set(ist) - set(ref))
            pro_task.append([mod, tid, f"{sum(z['gefunden'] for z in rows)}/{len(ref)}", ", ".join(extra) or "–",
                             fmt(mittel(z["aehnlich_aufgabe"] for z in rows)), fmt(mittel(z["aehnlich_eh"] for z in rows)),
                             fmt(mittel(z["zahlen_eh"] for z in rows)), fmt(mittel(z["formeln_eh"] for z in rows))])
        rows = [z for z in zeilen if z["modell"] == mod]
        g = [z for z in rows if z["gefunden"]]
        k, tin, tout = kosten(test_dir / mod)
        zusammenfassung.append([
            mod, f"{len(g)}/{len(rows)}",
            fmt(mittel(z["aehnlich_aufgabe"] for z in g)), fmt(mittel(z["aehnlich_eh"] for z in g)),
            fmt(mittel(z["aehnlich_kontext"] for z in g)), fmt(mittel(z["zahlen_eh"] for z in g)),
            fmt(mittel(z["formeln_eh"] for z in g)),
            f"{sum(bool(z['be_gleich']) for z in g)}/{len(g)}", f"{sum(bool(z['abbildung_gleich']) for z in g)}/{len(g)}",
            f"{k:.3f} $ ({tin:,} / {tout:,})".replace(",", ".")])

    out = ROOT / cfg["ergebnis"]
    out.mkdir(parents=True, exist_ok=True)
    with (out / "teilaufgaben.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(zeilen[0]))
        w.writeheader()
        w.writerows(zeilen)

    def tabelle(kopf, daten):
        return ["| " + " | ".join(kopf) + " |", "|" + "---|" * len(kopf), *["| " + " | ".join(d) + " |" for d in daten]]

    schlecht = sorted((z for z in zeilen if z["gefunden"] and z["aehnlich_eh"] is not None),
                      key=lambda z: z["aehnlich_eh"])[:15]
    fehlen = [z for z in zeilen if not z["gefunden"]]
    md = ["# LLM-Abschrift vs. Opus-Referenz", "",
          f"Referenz: `{cfg['referenz']}` (Claude Opus 5.5, Prompt v1), {len(cfg['testfaelle'])} PDFs.", "",
          "## Gesamt", *tabelle(["Modell", "gefunden", "Aufgabe", "EH", "Kontext", "Zahlen EH", "Formeln EH", "BE gleich",
                                 "Abbildung gleich", "Kosten (Tokens in/out)"], zusammenfassung), "",
          "Ähnlichkeit 1,00 = identischer Wortlaut. Unterschiede in Zeilennummern, BE-Markern und Markdown-Hervorhebung "
          "werden vorher entfernt. Die Referenz ist selbst eine LLM-Abschrift; Abweichungen in den schlechtesten Fällen "
          "unten am PDF prüfen.", "",
          "## Pro PDF", *tabelle(["Modell", "PDF", "gefunden", "zusätzliche IDs", "Aufgabe", "EH", "Zahlen EH", "Formeln EH"],
                                 pro_task), "",
          "## Teilaufgaben, die fehlen", *(f"- {z['modell']}: {z['task_id']}/{z['teilaufgabe']}" for z in fehlen), "",
          "## Niedrigste Ähnlichkeit im Erwartungshorizont",
          *tabelle(["Modell", "Teilaufgabe", "EH", "Zahlen EH", "Formeln EH"],
                   [[z["modell"], f"{z['task_id']}/{z['teilaufgabe']}", fmt(z["aehnlich_eh"]), fmt(z["zahlen_eh"]),
                     fmt(z["formeln_eh"])] for z in schlecht])]
    (out / "vergleich.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:8 + len(zusammenfassung)]))
    print(f"\n→ {out / 'vergleich.md'}, {out / 'teilaufgaben.csv'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
