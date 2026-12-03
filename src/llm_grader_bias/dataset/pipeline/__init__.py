"""Datensatz-Pipeline: von den PDFs zum fertigen Datensatz, ein Skript pro Schritt.

Reihenfolge (jeder Schritt liest nur, was die vorherigen geschrieben haben):

    s01_katalog          Aufgabenlisten von IQB und ISB einlesen        → data/processed/catalog.jsonl
    s02_download         PDFs laden (mit Cache)                         → data/raw/
    s03_auswahl          welche PDFs (Hörverstehen, ohne EH raus)        → data/processed/auswahl.jsonl
    s04_struktur         Parser: Teilaufgaben, BE, Zuordnung, Code      → data/processed/subtasks.jsonl
    s05_teilaufgaben     Text bereinigen, Einleitung/Material trennen    → data/processed/teilaufgaben.jsonl
    s06_markieren        alle Filterregeln an einer Stelle (filters.py)  → data/processed/dataset_full.jsonl
    s07_export           nutzbare Teilaufgaben + Trichter                → data/processed/dataset.jsonl, dataset.md
    s08_qualitaet        Prüfskript + Kennzahlen/Grafiken               → results/datenqualitaet/, results/datensatz/
    s09_studienauswahl   Pilot/Studie (Jahr, Mindest-BE, Quoten)         → data/pilot/pilot.jsonl

Geplant: ein Schritt „Abschrift per LLM“ (Formeln, Struktur) mit Prüfung gegen den PDF-Textlayer, der die
Texte aus s05 ersetzt. MinerU wurde getestet und verworfen (Begründung in Notion, Pipeline-Doku).

    python -m llm_grader_bias.dataset.pipeline 4 9        # Schritte 4 bis 9
    python -m llm_grader_bias.dataset.pipeline.s06_markieren --help
"""
