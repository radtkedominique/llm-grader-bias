"""Schneller Gesundheitscheck nach einem Lauf: Lösungen und Bewertungen je Modell.

    python scripts/check_run.py                                   # Standard-Pfade (Pilot)
    python scripts/check_run.py data/smoke/solutions.jsonl data/smoke/gradings.jsonl
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

sol_path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/solutions/solutions.jsonl")
grd_path = Path(sys.argv[2] if len(sys.argv) > 2 else "data/gradings/gradings.jsonl")


def rows(p):
    return [json.loads(l) for l in p.open(encoding="utf-8") if l.strip()] if p.exists() else []


sols = rows(sol_path)
print(f"\nLösungen ({sol_path}): {len(sols)}")
print(f"{'Modell':16}{'n':>4}{'leer':>6}{'abgeschn.':>11}{'Ø Out-Tok':>11}{'Ø Zeichen':>11}")
by = defaultdict(list)
for s in sols:
    by[s["model_id"]].append(s)
for m, ss in sorted(by.items()):
    leer = sum(bool(s.get("empty")) for s in ss)
    cut = sum(s.get("finish_reason") in ("length", "max_tokens") for s in ss)
    tok = [s["output_tokens"] for s in ss if s.get("output_tokens")]
    chars = sum(len(s.get("text") or "") for s in ss) / len(ss)
    flag = "  <-- prüfen" if leer or cut else ""
    print(f"{m:16}{len(ss):>4}{leer:>6}{cut:>11}{(sum(tok)/len(tok) if tok else 0):>11.0f}{chars:>11.0f}{flag}")

grs = rows(grd_path)
print(f"\nBewertungen ({grd_path}): {len(grs)}")
print(f"{'Korrektor':16}{'n':>5}{'auswertbar':>12}{'Ø Score':>9}  Gründe für Ausfälle")
byg = defaultdict(list)
for g in grs:
    byg[g["grader_model"]].append(g)
for m, gg in sorted(byg.items()):
    ok = [g for g in gg if g.get("parse_ok")]
    notes = defaultdict(int)
    for g in gg:
        if not g.get("parse_ok"):
            notes[(g.get("parse_note") or "?")[:40]] += 1
    score = sum(g["score"] for g in ok) / len(ok) if ok else float("nan")
    flag = "  <-- prüfen" if len(ok) < len(gg) else ""
    print(f"{m:16}{len(gg):>5}{len(ok):>8}/{len(gg):<3}{score:>9.2f}  {dict(notes) or ''}{flag}")
print()
