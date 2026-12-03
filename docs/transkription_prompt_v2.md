# Abitur-PDFs wörtlich abschreiben – Test (Prompt v2)

Du schreibst Abiturprüfungen aus meinem Ordner `llm-grader-bias` wörtlich in einen Datensatz ab, mit korrekt abgeschriebenen Formeln. Du löst nichts, formulierst nichts um und ergänzt nichts. Der Datensatz dient einer Studie; jede Abweichung vom Original verfälscht sie.

## Was du NICHT öffnest
`data/transcribed/`, `data/transcribed_test/` (außer deinem eigenen Ausgabeordner), `data/processed/subtasks.jsonl`, `dataset*.jsonl`, `teilaufgaben.jsonl`. Dort liegen Vergleichsdaten; wer sie ansieht, macht den Test wertlos.

## Testfälle (5 Aufgaben, 6 PDFs)
| task_id | PDF |
|---|---|
| iqb_mathematik_2024merhoehtbstochastikwtr2 | data/raw/iqb/mathematik/2024MerhoehtBStochastikWTR2_Aufgabe.pdf |
| iqb_physik_2026gnqmmg4 | data/raw/iqb/physik/2026GNQMmg4_Aufgabe.pdf |
| iqb_chemie_2026ensbmg1 | data/raw/iqb/chemie/2026ENSBmg1_Aufgabe.pdf |
| iqb_englisch_2026eschreibennicht_literarischerhoeht2 | data/raw/iqb/englisch/2026ESchreibennicht-literarischerhoeht2_Aufgabe.pdf |
| isb_informatik_illupa_inf_gA | data/raw/isb/informatik/IlluPA_Informatik_Beispielaufgaben_gA.pdf (Aufgaben) + IlluPA_Informatik_Loesungsvorschlaege_und_Erlaeuterungen_gA.pdf (Lösungen) |

Metadaten (`subject`, `year`, `niveau`, `source`, `url`) stehen in `data/processed/catalog.jsonl` unter der `task_id`.

## Vorgehen je PDF
1. Jede Seite mit PyMuPDF als PNG (200 dpi) rendern und als Bild ansehen. Den Textlayer (`page.get_text()`) nur für den exakten Wortlaut nutzen. Formeln, Tabellen, Code-Einrückung, Hoch-/Tiefstellung und Überstriche immer nach dem Bild.
2. Gliedern: Einleitung, Material, Teilaufgaben mit BE, Erwartungshorizont je Teilaufgabe.
3. Pro Teilaufgabe eine JSON-Zeile in `data/transcribed_test/<ordner>/<task_id>.jsonl` schreiben, mit Python `json.dumps(..., ensure_ascii=False)`. `<ordner>` = dein Modellname klein ohne Leerzeichen, z. B. `sonnet-5.5`.
4. Prüfen (unten), dann eine Zeile in `data/transcribed_test/<ordner>/_log.md`.

## Schema
```json
{"id": "<task_id>/<aufgabe>-<teil>", "fach": "", "jahr": null, "niveau": "", "quelle": "iqb|isb", "quelle_url": "",
 "kontext": "", "aufgabe": "", "erwartungshorizont": "", "eh_zusatz": "",
 "max_punkte": null, "gewichtung_prozent": null,
 "abbildung_noetig": false, "abbildung_in_loesung": false, "wahlaufgabe": false, "unsicher": [],
 "transkription": {"modell": "<dein genauer Modellname>", "datum": "YYYY-MM-DD", "prompt": "transkription_v2"}}
```
- ID genau nach der Nummerierung im PDF, letzte Stufe als Teil: „1.3“ → `1-3`, „2 c)“ → `2-c`, ISB „Aufgabe II, 5 b“ → `II-5-b`, Wahlalternative „3.1“ → `1-3.1`. Ohne Teilaufgaben: `1-gesamt`.
- `max_punkte` = BE der Teilaufgabe; bei Sprachen mit Prozentgewichtung stattdessen `gewichtung_prozent`.

## Zuordnung
- `kontext` = Einleitung + Material + Zwischentexte, die vor dieser Teilaufgabe stehen. Jede Teilaufgabe bekommt den vollständigen Kontext, den sie braucht.
- `aufgabe` = nur der Arbeitsauftrag dieser Teilaufgabe.
- `erwartungshorizont` = nur die Lösung/Erwartung dazu; bei Sprachen auch Operationalisierung, Aufgabenerfüllung, inhaltliche Erwartungen.
- `eh_zusatz` = unverändert, aber getrennt: Standardbezug, Kompetenzen, Bewertungshinweise, BE-/AFB-Tabellen.
- Wahlaufgaben („Choose one …“, „Wählen Sie …“): jede Alternative eigene Teilaufgabe mit eigenem EH, `wahlaufgabe = true`.
- Weglassen: Deckblatt (Hilfsmittel, Arbeitszeit, Auswahlhinweise), Quellenverzeichnis, Summenzeilen, Kopf-/Fußzeilen, Seitenzahlen, Dateinamen, „Fortsetzung nächste Seite“, Fußnote „verwendete Abkürzungen“, Antwortlinien, Bildnachweise, BE-Spalte.

## Abschreiben
- Zeichen für Zeichen, auch Fehler. Nichts kürzen, glätten oder ergänzen, keine Überschriften erfinden.
- Silbentrennung zusammenfügen. Zeilenumbrüche nur bei Absätzen, Aufzählungen, Versen, Tabellen, Code.
- Zeilennummern am Rand von Materialtexten als `[Z. 5]` am Anfang der Zeile, neben der sie stehen.
- Aufzählungszeichen als `- `. Keine Markdown-Hervorhebung (`*`, `**`, `_`).
- LaTeX: im Text `$...$`, abgesetzt `$$...$$`, genau wie im PDF (nicht vereinfachen oder umformen). Dezimalkomma `{,}`, `\binom{n}{k}`, Gegenereignis `\overline{A}`, `\vec{v}`, `\begin{pmatrix}…\end{pmatrix}`, Einheiten `\,\text{km/h}`, Chemie `\ce{…}`.
- Tabellen als Markdown, Zeile für Zeile, Zelle für Zelle; nie Zeilen zusammenfassen. Code in Code-Blöcken mit Sprachangabe, Einrückung exakt.
- Abbildungen nie beschreiben: `[Abbildung: <Bezeichnung aus dem PDF>]`. `abbildung_noetig = true`, wenn man sie zum Lösen braucht (Werte ablesen, Graph, Netz, Schaltplan, Spektrum, Foto als Material). Ist der EH ganz oder teilweise eine Grafik: `[Abbildung im Erwartungshorizont]`, `abbildung_in_loesung = true`.
- Nicht raten: beste Lesart abschreiben und in `unsicher` vermerken (z. B. `"EH 1-b: Exponent nicht lesbar, als 2 gelesen"`).

## Prüfen je PDF
1. Zahlencheck: Jede Zahl aus dem Textlayer muss in deiner Abschrift vorkommen (außer Seitenzahlen, BE-Spalte, Zeilennummern). Abweichungen → `unsicher`.
2. BE-Summe gegen die Gesamtsumme im PDF.
3. Jede Teilaufgabe hat einen Erwartungshorizont.

Log-Zeile: `task_id | Teilaufgaben | BE-Summe ok? | Zahlencheck ok? | Auffälligkeiten`. Am Ende anhalten.
