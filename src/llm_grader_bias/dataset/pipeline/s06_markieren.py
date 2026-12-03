"""Schritt 6: jede Teilaufgabe nach den Regeln in filters.py markieren → data/processed/dataset_full.jsonl

    python -m llm_grader_bias.dataset.pipeline.s06_markieren

Zusätzlich zu filters.REGELN: `dublette` (gleiche Aufgabe und gleicher Erwartungshorizont wie eine frühere
Teilaufgabe, v. a. Mathe WTR- vs. CAS-Fassung). Nichts wird gelöscht – dataset_full.jsonl enthält alle.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from .filters import REGELN, markieren
from .paths import FULL, TEILAUFGABEN


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--inp", type=Path, default=TEILAUFGABEN)
    ap.add_argument("--out", type=Path, default=FULL)
    args = ap.parse_args(argv)
    rows = [json.loads(l) for l in args.inp.open(encoding="utf-8")]
    seen, c = set(), Counter()
    norm = lambda t: re.sub(r"\W+", "", (t or "").lower())
    for r in rows:
        r["markierungen"] = markieren(r)
        k = hashlib.sha1((norm(r["aufgabe"]) + "|" + norm(r["erwartungshorizont"])).encode()).hexdigest()
        if k in seen:
            r["markierungen"].append("dublette")
        seen.add(k)
        r["nutzbar"] = not r["markierungen"]
        c.update(r["markierungen"] or ["nutzbar"])
    args.out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} Teilaufgaben → {args.out}")
    for name in [n for n, _ in REGELN] + ["dublette", "nutzbar"]:
        print(f"  {name:32} {c[name]:5}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
