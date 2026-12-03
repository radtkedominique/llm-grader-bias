"""Alle Regeln, nach denen Teilaufgaben markiert werden – an einer Stelle.

Jede Regel bekommt eine Teilaufgabe (Zeile aus teilaufgaben.jsonl) und gibt True zurück, wenn sie zutrifft.
Die Reihenfolge in REGELN ist auch die Reihenfolge im Trichter (Schritt 9). Eine Teilaufgabe kann mehrere
Markierungen haben; nutzbar ist sie nur ohne Markierung.
"""
from __future__ import annotations

import re

from ..layout import fragment_ratio

FIG = re.compile(r"(Abb\.|Abbildung|Grafik|diagramm|Graph(en)?\b|Skizze|Foto|Karikatur|Cartoon|Schaubild|"
                 r"Bild\s*\d|Figure|Fig\.|nachstehend|untenstehend|obenstehend)", re.I)
VERWEIS_TEILAUFGABE = re.compile(r"(in|aus|von|zu)\s+(der\s+)?Teilaufgabe\s+\d+\s*[a-h]?\b[^.]{0,40}"
                                 r"(dargestellt|abgebildet|gezeigt|angegeben|beschrieben|gegeben)", re.I)
MATERIAL_REF = re.compile(r"\(\s*M\s?\d|Material|\bM\s?\d\b|Abb", re.I)
MATERIAL_REF_STRICT = re.compile(r"\(\s*M\s?\d|\bMaterial\s*\d|\bM\s?\d\b")
EH_FIG = re.compile(r"(der|aus der|in der|gemäß|laut|siehe)\s+Abb(ildung|\.)|Abbildung\s*\d*\s*(ist|kann)?\s*"
                    r"(zu\s+)?entnehm|abgelesen|ablesen", re.I)
DRAW = re.compile(r"\b(zeichnen|skizzieren|einzeichnen)\b|\bSkizze\b|(in|als|mit)\s+(einem|einer)?\s*\w*"
                  r"(diagramm|schema|skizze|zeichnung)\b|schematisch dar|grafisch dar", re.I)
WAHL = re.compile(r"Choose one of the following|Choisissez|Wählen Sie (eine|einen)", re.I)
PUA = re.compile(r"[-]")


def _felder(r):
    return [r.get(f) or "" for f in ("einleitung", "material", "aufgabe", "erwartungshorizont")]


REGELN = [
    ("zuordnung_unsicher", lambda r: r["split_confidence"] != "high"),
    ("ohne_erwartungshorizont", lambda r: not (r["erwartungshorizont"] or "").strip()),
    ("materialtext_fehlt", lambda r: any("Materialtext fehlt" in n for n in r.get("split_notes", []))),
    ("material_verweis_ohne_material", lambda r: bool(MATERIAL_REF_STRICT.search(r["aufgabe"]))
                                                 and not r["material"].strip() and "Material" not in r["einleitung"]),
    ("abbildung_noetig", lambda r: bool(
        FIG.search(r["einleitung"] + "\n" + r["aufgabe"])
        or (FIG.search(r["material"]) and MATERIAL_REF.search(r["aufgabe"]))
        or EH_FIG.search(r["erwartungshorizont"]))),
    ("zeichnen", lambda r: bool(DRAW.search(r["aufgabe"]))),
    ("verweis_auf_andere_teilaufgabe", lambda r: bool(VERWEIS_TEILAUFGABE.search(r["aufgabe"]))),
    ("formeln_zerfallen", lambda r: any(t and fragment_ratio(t) >= 0.3 for t in _felder(r))
                                    or any(PUA.search(t) for t in _felder(r))),
    ("wahlaufgabe", lambda r: bool(WAHL.search(r["aufgabe"]))),
]


def markieren(r: dict) -> list[str]:
    return [name for name, regel in REGELN if regel(r)]
