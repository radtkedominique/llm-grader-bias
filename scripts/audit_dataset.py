"""Datenqualität prüfen: Heuristiken für Kontext, Aufgabe und Erwartungshorizont je Teilaufgabe.

    python scripts/audit_dataset.py                         # data/processed/dataset.jsonl
    python scripts/audit_dataset.py data/pilot/pilot.jsonl

Ausgabe: results/datenqualitaet/flags.csv (eine Zeile pro Befund) und eine Übersicht im Terminal.
Heuristiken liefern Kandidaten, keine Urteile – Stichproben von Hand prüfen.
"""
import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, "src")
from llm_grader_bias.dataset.layout import fragment_ratio  # noqa: E402

src = Path(sys.argv[1] if len(sys.argv) > 1 else "data/processed/dataset.jsonl")
rows = [json.loads(l) for l in src.open(encoding="utf-8") if l.strip()]
FOREIGN = {"englisch", "franzoesisch"}

JUNK = re.compile(r"Seite \d+ von \d+|\.docx\b|Fortsetzung|Gemeinsame[rn]? Abituraufgabenpool|Pool für das Jahr|"
                  r"Aufgabe für das Fach|Kurzbeschreibung|Anforderungsniveau\s+Prüfungsteil|Prüfungsteil\s+Sachgebiet")
SECTION_LEAK = re.compile(r"^\s*(\d\s+)?(Erwartungshorizont|Standardbezug|Bewertungshinweise|Lösungsvorschl(ag|äge))\b", re.M)
COMPETENCE = re.compile(r"Bildungsstandards|Die Schülerinnen und Schüler können|Anforderungsbereich|\bAFB\b|\bK[1-6]\b.*\bK[1-6]\b")
FIGURE_SOFT = re.compile(r"(diagramm|Tabelle|Abbildung|Abb\.|Grafik|Graph|Skizze|Zeichnung|Material\s*\d|M\s?\d\b|Anlage|Datei|Arbeitsblatt|beigefügt)", re.I)
BLANKS = re.compile(r"_{8,}")
ODD_CHARS = re.compile(r"[�-□]")      # Ersatzzeichen, Private-Use (Symbolfonts), Kästchen
SUB_MARKER = re.compile(r"^\s*(?:\d\s+)?[b-h]\s+[A-ZÄÖÜ][a-zäöü]+.{20,}Sie\b", re.M)   # „b Berechnen Sie …“
OPERATOR = re.compile(r"\bSie\b|\bIhre?[nmrs]?\b|\b(you|your|vous|votre)\b|\bimplementier|\bErgänz|\bschreib", re.I)
TRAILING_NUM = re.compile(r"\n\s*\d{1,2}\s*$")              # BE-Zahl am Ende hängen geblieben


def short(t, n=140):
    return re.sub(r"\s+", " ", (t or ""))[:n]


flags = []   # (id, fach, feld, kategorie, detail)


def flag(r, feld, kat, detail=""):
    flags.append((r["id"], r["fach"], feld, kat, short(detail)))


norm = lambda t: re.sub(r"\W+", "", (t or "").lower())
by_aufgabe = defaultdict(list)
for r in rows:
    by_aufgabe[norm(r["aufgabe"])].append(r)

for r in rows:
    k, a, e, fach = r["kontext"] or "", r["aufgabe"] or "", r["erwartungshorizont"] or "", r["fach"]
    for feld, t in (("kontext", k), ("aufgabe", a), ("erwartungshorizont", e)):
        if m := JUNK.search(t):
            flag(r, feld, "Kopf-/Fußzeilen-Reste", m.group(0))
        if m := SECTION_LEAK.search(t):
            flag(r, feld, "Abschnittsüberschrift im Text", m.group(0))
        if m := ODD_CHARS.search(t):
            flag(r, feld, "Sonderzeichen/Symbolfont", repr(t[max(0, m.start()-30):m.end()+30]))
        if t and fragment_ratio(t) >= 0.3:
            flag(r, feld, "Formeln zerfallen (>=30 % Bruchstücke)", f"{fragment_ratio(t):.2f}")
        elif t and 0.15 <= fragment_ratio(t) < 0.3:
            flag(r, feld, "teilweise Bruchstücke (15–30 %)", f"{fragment_ratio(t):.2f}")
    # Kontext
    if not k.strip() and fach == "mathematik":
        flag(r, "kontext", "Kontext leer", a)
    if m := SUB_MARKER.search(k):
        flag(r, "kontext", "andere Teilaufgabe im Kontext", m.group(0))
    # Aufgabe
    if len(a.strip()) < 30:
        flag(r, "aufgabe", "Aufgabe sehr kurz", a)
    if a and not OPERATOR.search(a) and fach not in FOREIGN:
        flag(r, "aufgabe", "kein Arbeitsauftrag erkennbar", a)
    if m := SUB_MARKER.search(a):
        flag(r, "aufgabe", "nächste Teilaufgabe angehängt", m.group(0))
    if BLANKS.search(a):
        flag(r, "aufgabe", "Lückenformular (____)", a)
    if TRAILING_NUM.search(a):
        flag(r, "aufgabe", "Zahl am Ende (BE-Rest?)", a[-60:])
    if m := FIGURE_SOFT.search(a):
        flag(r, "aufgabe", "Verweis auf Abbildung/Tabelle/Material/Anlage", m.group(0) + " | " + a)
    # Erwartungshorizont
    if len(e.strip()) < 15:
        flag(r, "erwartungshorizont", "EH leer/sehr kurz", e)
    if m := COMPETENCE.search(e):
        flag(r, "erwartungshorizont", "Kompetenz-/Standardtext statt Lösung", m.group(0))
    if m := SUB_MARKER.search(e):
        flag(r, "erwartungshorizont", "andere Teilaufgabe im EH", m.group(0))
    if r["max_punkte"] and len(e) / r["max_punkte"] < 12:
        flag(r, "erwartungshorizont", "EH sehr knapp für die BE", f"{len(e)} Zeichen / {r['max_punkte']} BE")
    if norm(a) and len(norm(a)) > 40 and norm(a) in norm(e):
        flag(r, "erwartungshorizont", "EH enthält Aufgabentext", e)
    # Informatik-Code
    if fach == "informatik":
        for m in re.finditer(r"^(\s*)(def |class |for |while |if )[^\n]*:\s*\n(\s*)\S", e, re.M):
            if len(m.group(3)) <= len(m.group(1)):
                flag(r, "erwartungshorizont", "Python-Einrückung fehlt", m.group(0))
                break
    # Punkte
    if r["max_punkte"] is not None and (r["max_punkte"] <= 0 or r["max_punkte"] > 30):
        flag(r, "punkte", "BE unplausibel", str(r["max_punkte"]))
    if r["max_punkte"] is None and r["gewichtung_prozent"] is None:
        flag(r, "punkte", "weder BE noch Gewichtung", "")

# gleiche Aufgabe, anderer EH (Fehlzuordnung?) – nur wenn Aufgabentext lang genug
for key, rs in by_aufgabe.items():
    if len(key) > 40 and len({norm(x["erwartungshorizont"]) for x in rs}) > 1:
        for x in rs:
            flag(x, "erwartungshorizont", "gleiche Aufgabe, anderer EH", f"{len(rs)} Varianten")

out = Path("results/datenqualitaet/flags.csv")
out.parent.mkdir(parents=True, exist_ok=True)
with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id", "fach", "feld", "kategorie", "detail"])
    w.writerows(flags)

ids_flagged = {f[0] for f in flags}
print(f"{src}: {len(rows)} Teilaufgaben, {len(ids_flagged)} mit mindestens einem Befund, {len(flags)} Befunde → {out}\n")
cnt = Counter((f[2], f[3]) for f in flags)
by_fach = defaultdict(Counter)
for f in flags:
    by_fach[(f[2], f[3])][f[1]] += 1
for (feld, kat), n in sorted(cnt.items(), key=lambda x: (x[0][0], -x[1])):
    print(f"{feld:19} {kat:48} {n:4}   {dict(by_fach[(feld, kat)])}")
