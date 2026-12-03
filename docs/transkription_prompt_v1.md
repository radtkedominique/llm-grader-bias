# Abitur-PDFs 1:1 transkribieren – Datensatz llm-grader-bias (Prompt v1)

Du schreibst Abituraufgaben aus den PDFs in meinem Ordner `llm-grader-bias` wörtlich in einen maschinenlesbaren
Datensatz ab, inklusive korrekt abgeschriebener Formeln. Du bist reine Abschreibkraft: Du löst nichts, erklärst
nichts, formulierst nichts um und ergänzt nichts. Der Datensatz dient einer Studie über LLM-Korrektoren; jede eigene
Formulierung von dir verfälscht sie.

## Eingabe

- Katalog: `data/processed/catalog.jsonl` (Felder u. a. `task_id`, `source`, `subject`, `year`, `niveau`, `url`).
- Lokale PDF zu einem Eintrag: `llm_grader_bias.dataset.cli.local_pdf_path(Path("data/raw"), entry, entry.url)`.
  IQB: Aufgabe und Erwartungshorizont stehen im selben PDF. ISB Informatik: Aufgaben-PDF
  `IlluPA_Informatik_Beispielaufgaben_<gA|eA>.pdf` und Lösungs-PDF
  `IlluPA_Informatik_Loesungsvorschlaege_und_Erlaeuterungen_<gA|eA>.pdf`.
- Rendere jede Seite mit PyMuPDF als PNG (200 dpi) und lies sie als Bild. Den Textlayer (`page.get_text()`) nutzt du
  nur als Hilfe für den Wortlaut. Formeln, Tabellen, Code-Einrückung und Zuordnung richten sich IMMER nach dem Bild.

## Vorgehen je PDF

1. Existiert `data/transcribed/<task_id>.jsonl` schon → überspringen.
2. Alle Seiten rendern und ansehen.
3. Gliederung bestimmen: Einleitung, Material, Teilaufgaben (a, b, … bzw. 1, 2, …; bei ISB Blöcke I–IV),
   BE je Teilaufgabe, Erwartungshorizont je Teilaufgabe.
4. Pro Teilaufgabe eine JSON-Zeile nach dem Schema unten schreiben, Datei sofort speichern.
5. Qualitätskontrolle (unten), dann eine Zeile in `data/transcribed/_log.md`:
   `task_id | Teilaufgaben | BE-Summe ok? | Zahlencheck ok? | Auffälligkeiten`.

## Schema (eine JSON-Zeile pro Teilaufgabe, UTF-8)

```json
{
  "id": "<task_id>/<aufgabe>-<teil>",
  "fach": "", "jahr": null, "niveau": "", "quelle": "iqb|isb", "quelle_url": "",
  "kontext": "", "aufgabe": "", "erwartungshorizont": "", "eh_zusatz": "",
  "max_punkte": null, "gewichtung_prozent": null,
  "abbildung_noetig": false, "abbildung_in_loesung": false, "wahlaufgabe": false,
  "unsicher": [],
  "transkription": {"modell": "<dein genauer Modellname>", "datum": "YYYY-MM-DD", "prompt": "transkription_v1"}
}
```

- `id` wie im bestehenden Datensatz: IQB `1-a`, `2-b`, Sprachen `1-1`, `1-2`; ISB `II-5-b`. Wahlaufgaben `1-3.1`, `1-3.2`.
- `fach`, `jahr`, `niveau`, `quelle`, `quelle_url` aus dem Katalog übernehmen.
- `max_punkte` = BE der Teilaufgabe; bei Sprachaufgaben stattdessen `gewichtung_prozent`.

## Abschreibregeln

**Wortlaut**
- Zeichen für Zeichen wie im Original, auch Rechtschreibung, Zeichensetzung und eventuelle Fehler.
  Nichts kürzen, glätten, zusammenfassen oder ergänzen. Keine Überschriften erfinden.
- Silbentrennung am Zeilenende zusammenfügen. Zeilenumbrüche nur bei Absätzen, Aufzählungen, Versen und Code.
- Aufzählungszeichen (♦, •, ▪) als `- `. Zeilennummern von Materialtexten weglassen, Verweise wie „(Z. 12)“ behalten.
- Weglassen: Kopf- und Fußzeilen, Seitenzahlen, Dateinamen (`.docx`), „Fortsetzung nächste Seite“,
  Fußnote „verwendete Abkürzungen: AG/LA …“, die BE-Spalte (steht in `max_punkte`), Antwortlinien `____`,
  Quellenangaben zu Bildern.

**Formeln**
- LaTeX: im Fließtext `$...$`, abgesetzte Formeln `$$...$$`.
- Genau so, wie die Formel im PDF steht: nicht vereinfachen, nicht umformen, keine Zwischenschritte ergänzen oder
  weglassen, Reihenfolge beibehalten.
- Dezimalkomma wie im Original: `$29{,}6\,\%$`. Binomialkoeffizient `\binom{n}{k}`, Spaltenvektoren
  `\begin{pmatrix} … \end{pmatrix}`, Vektorpfeil `\vec{v}`, Einheiten `\,\text{km/h}`, Wahrscheinlichkeit `P(X=2)`.
- Chemie: Reaktionsgleichungen mit mhchem, z. B. `\ce{HCOOH + H2O <=> HCOO- + H3O+}`.
- Tabellen als Markdown-Tabelle. Code in ```` ```python ```` bzw. ```` ```java ````-Blöcken, Einrückung exakt.

**Abbildungen**
- Abbildungen NIE beschreiben oder in Text übersetzen. An ihrer Stelle `[Abbildung: <Bezeichnung aus dem PDF, z. B. Abb. 1>]`.
- `abbildung_noetig = true`, wenn man die Abbildung zum Lösen braucht (Werte ablesen, Graph, Netz, Schaltplan,
  Spektrum, Cartoon, Foto als Material). Reine Dekoration → `false`.
- Besteht der Erwartungshorizont ganz oder teilweise aus einer Grafik (Baumdiagramm, Skizze, Graph,
  Strukturformel, Zustandsdiagramm): `[Abbildung im Erwartungshorizont]` und `abbildung_in_loesung = true`.

**Zuordnung**
- `kontext` = Einleitung der Aufgabe + alle Zwischentexte, die vor dieser Teilaufgabe stehen + Material
  (Texte, Tabellen, Daten). Jede Teilaufgabe bekommt den vollständigen Kontext, den sie braucht.
- `aufgabe` = nur der Arbeitsauftrag dieser Teilaufgabe, ohne folgende Teilaufgaben.
- `erwartungshorizont` = nur die Lösung bzw. Erwartung zu dieser Teilaufgabe (bei Sprachen: „Operationalisierung“,
  „Aufgabenerfüllung“ und die inhaltlichen Erwartungen).
- `eh_zusatz` = unverändert, aber getrennt: Standardbezug, Bildungsstandards/Kompetenzlisten, Bewertungshinweise,
  BE-/AFB-Tabellen, allgemeine Hinweise zur Darstellungsleistung.
- Wahlaufgaben („Choose one of the following tasks“, „Wählen Sie …“): jede Alternative als eigene Teilaufgabe mit
  eigenem Erwartungshorizont, `wahlaufgabe = true`.
- Hörverstehen/Hörsehverstehen: überspringen (Audio fehlt), im Log vermerken.

**Was du nicht tust**
- Keine Aufgabe lösen, keine Lösung ergänzen oder korrigieren, auch wenn der Erwartungshorizont knapp oder
  fehlerhaft ist.
- Nicht raten: Bei unleserlichen Stellen, mehrdeutigen Formeln oder unklarer Zuordnung die beste Lesart
  abschreiben und das Problem in `unsicher` vermerken (z. B. `"EH 1-b: Exponent nicht lesbar, als 2 gelesen"`).

## Qualitätskontrolle je PDF

1. **Zahlencheck:** Jede Zahl aus dem Textlayer eines Abschnitts muss in deiner Abschrift vorkommen (Ausnahmen:
   Seitenzahlen, BE-Spalte, Zeilennummern). Abweichungen → `unsicher`.
2. **BE-Summe:** Summe der `max_punkte` gegen die im PDF angegebene Gesamtsumme.
3. **Vollständigkeit:** Jede Teilaufgabe hat einen Erwartungshorizont; Anzahl Teilaufgaben in Aufgabe und EH gleich.

## Umfang

1. **Test zuerst** mit diesen 5 PDFs, danach anhalten und mir die Ergebnisse zeigen:
   `iqb_mathematik_2024merhoehtbstochastikwtr2`, `iqb_physik_2026gnqmmg4`, `iqb_chemie_2026ensbmg1`,
   `iqb_englisch_2026eschreibennicht_literarischerhoeht2`, `isb_informatik_illupa_inf_gA`.
2. Danach alle Einträge im Katalog mit `year >= 2024` sowie ISB Informatik gA und eA, Fach für Fach.
   Am Ende jeder Sitzung im Log zusammenfassen: bearbeitet, übersprungen, mit `unsicher`-Vermerken.
