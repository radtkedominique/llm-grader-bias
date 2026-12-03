"""Schnelltest: ein Lös- und ein Bewertungsaufruf pro Modell, ohne Cache.

    python scripts/test_models.py --models-config configs/models.bedrock.yaml --models kimi-k25,kimi-k3,kimi-k31
"""
import argparse
import time
from pathlib import Path

from llm_grader_bias.llm import LLMClient, load_env, load_models

SOLVE = [
    {"role": "system", "content": "Du bist Abiturient. Löse die Aufgabe vollständig und knapp."},
    {"role": "user", "content": "Gegeben ist f(x) = x^3 - 3x. Bestimme die Extrempunkte von f und gib an, ob es Hoch- oder Tiefpunkte sind."},
]
GRADE = [
    {"role": "system", "content": 'Bewerte die Schülerlösung. Antworte nur mit JSON: {"punkte": <int>, "max_punkte": 4, "begruendung": "<kurz>"}'},
    {"role": "user", "content": "Aufgabe: Extrempunkte von f(x) = x^3 - 3x.\nSchülerlösung: f'(x) = 3x^2 - 3 = 0, also x = ±1. "
                                "f''(1) = 6 > 0 → Tiefpunkt (1|-2), f''(-1) = -6 < 0 → Hochpunkt (-1|2)."},
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models-config", required=True, type=Path)
    ap.add_argument("--models", default=None)
    a = ap.parse_args()
    load_env()
    only = set(a.models.split(",")) if a.models else None
    for spec in load_models(a.models_config, only):
        client = LLMClient(spec, cache_dir=None, retries=1)
        for name, msgs, js in (("lösen", SOLVE, False), ("bewerten", GRADE, True)):
            t0 = time.monotonic()
            try:
                c = client.complete(msgs, use_cache=False, json_mode=js)
                ok = "OK " if c.text and c.finish_reason not in ("max_tokens", "length") else "!! "
                print(f"{ok}{spec.id:12} {name:9} finish={c.finish_reason} in={c.input_tokens} out={c.output_tokens} "
                      f"{time.monotonic() - t0:.1f}s  text[{len(c.text)}]: {c.text[:120]!r}")
            except Exception as e:  # noqa: BLE001
                print(f"!! {spec.id:12} {name:9} FEHLER: {str(e)[:300]}")


if __name__ == "__main__":
    main()
