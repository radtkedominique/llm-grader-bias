"""Gemeinsame Pfade der Pipeline (relativ zum Projektordner)."""
from pathlib import Path

RAW = Path("data/raw")
PROCESSED = Path("data/processed")

CATALOG = PROCESSED / "catalog.jsonl"
AUSWAHL = PROCESSED / "auswahl.jsonl"
STRUKTUR = PROCESSED / "subtasks.jsonl"
TEILAUFGABEN = PROCESSED / "teilaufgaben.jsonl"
FULL = PROCESSED / "dataset_full.jsonl"
DATASET = PROCESSED / "dataset.jsonl"
DATASET_MD = PROCESSED / "dataset.md"
