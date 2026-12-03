#!/bin/zsh
# Doppelklick im Finder: bewertet die Pilot-Lösungen mit den GPT-Modellen (LiteLLM).
# Fortsetzbar: bereits vorhandene Bewertungen werden übersprungen.
cd "$(dirname "$0")"
caffeinate -i uv run python -m llm_grader_bias.grade \
  --tasks data/pilot/pilot_opus26.jsonl \
  --solutions data/solutions/pilot_opus26.jsonl \
  --out data/gradings/pilot_opus26.jsonl \
  --models-config configs/models.litellm.yaml
echo; echo "Fertig – Fenster kann geschlossen werden."; read
