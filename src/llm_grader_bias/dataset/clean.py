"""Text aufräumen, bevor er in den Datensatz geht: Silbentrennung und wiederkehrende Fußnoten.

- Silbentrennung am Zeilenende: „gelegent-\\nlich“ → „gelegentlich“. Bindestrich-Komposita bleiben:
  „Online-\\nVersandhandel“ → „Online-Versandhandel“, Ergänzungsstrich bleibt: „Ein-\\nund Ausgabe“ → „Ein- und Ausgabe“.
  In Englisch/Französisch wird nur der Umbruch entfernt, der Bindestrich bleibt („well-known“).
- Symbolschrift-Zeichen (Private-Use-Codes) → Unicode, nur eindeutige (=, ⋅, ≈, ≤, ≥, °, →, …). Mehrdeutige
  (z. B. U+F072: ρ in „Symbol“, Vektorpfeil in „MT Extra“) bleiben und werden in Schritt 8 markiert.
- Fußnote der IQB-Mathe-PDFs „1 verwendete Abkürzungen: AG/LA – Analytische Geometrie …“ samt Folgezeilen.
"""

from __future__ import annotations

import re

ERGAENZUNG = r"(?:und|oder|bzw\.|sowie|als|bis|wie|noch)\b"
FOREIGN = {"englisch", "franzoesisch"}

FOOTNOTE_START = re.compile(r"^\s*(?:\d\s+)?(?:verwendete\s+)?Abkürzungen:\s*AG/LA")
FOOTNOTE_CONT = re.compile(r"AG/LA|^\s*(?:rie/)?Lineare\s+Algebra|^\s*Algebra\s+\(Alternative|Alternative\s+A\d\)")


SYMBOLS = {"\uf03d": "=", "\uf02b": "+", "\uf02d": "−", "\uf0b4": "×", "\uf0d7": "⋅", "\uf0bb": "≈",
           "\uf0a3": "≤", "\uf0b3": "≥", "\uf0b0": "°", "\uf0ae": "→", "\uf0e0": "→", "\uf0de": "⇒",
           "\uf0db": "⇔", "\uf0b9": "≠", "\uf0b1": "±"}


def map_symbols(text: str) -> str:
    return "".join(SYMBOLS.get(ch, ch) for ch in text)


def drop_footnotes(text: str) -> str:
    out, skipping = [], False
    for line in text.split("\n"):
        if FOOTNOTE_START.match(line):
            skipping = True
            continue
        if skipping and FOOTNOTE_CONT.search(line):
            continue
        skipping = False
        out.append(line)
    return "\n".join(out).strip("\n")


def dehyphenate(text: str, fach: str = "") -> str:
    if fach in FOREIGN:
        return re.sub(r"(?<=[^\W\d_])-\n(?=[^\W\d_])", "-", text)
    text = re.sub(rf"(?<=[^\W\d_])-\n(?={ERGAENZUNG})", "- ", text)           # Ein- und Ausgabe
    text = re.sub(r"(?<=[^\W\d_])-\n(?=[a-zäöüß])", "", text)                  # Silbentrennung
    text = re.sub(r"(?<=[^\W\d_])-\n(?=[A-ZÄÖÜ])", "-", text)                  # Bindestrich-Kompositum
    return text


def clean(text: str | None, fach: str = "") -> str | None:
    if not text:
        return text
    return map_symbols(dehyphenate(drop_footnotes(text), fach))
