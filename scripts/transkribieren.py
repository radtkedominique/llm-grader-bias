"""Abitur-PDFs per LLM abschreiben (Testlauf gegen die Opus-Referenz).

    uv run python scripts/transkribieren.py --modell nova2lite
    uv run python scripts/transkribieren.py --modell gemma3
    uv run python scripts/transkribieren.py --modell nova2lite --tasks iqb_physik_2026gnqmmg4 --neu

Zwei Stufen, beide mit demselben Modell:
  1. Seite: jede PDF-Seite einzeln als Bild (JPEG) + Textlayer → Markdown mit LaTeX   (prompts/transkription_seite_v2.md)
  2. Struktur: alle Seitentexte (nur Text) → Aufgaben/Teilaufgaben mit @@-Markern          (prompts/transkription_struktur_v2.md)
Seitenweise, weil ganze PDFs (bis 28 Seiten) die Bildgrenzen pro Anfrage sprengen und sich so jede Seite
einzeln gegen ihren Textlayer prüfen lässt.

Ausgabe in <ausgabe>/<modell>/:
  <task_id>/seite_<datei>_<nr>.md      Stufe 1 (wird bei erneutem Lauf übersprungen, außer --neu)
  <task_id>/struktur.txt               Stufe 2, Rohantwort mit @@-Markern (wird wiederverwendet)
  <task_id>/struktur.json              Stufe 2, gelesen (nur zur Ansicht)
  <task_id>.jsonl                      eine Zeile pro Teilaufgabe, gleiches Schema wie data/transcribed/
  _aufrufe.csv                         Tokens, Dauer, Kosten pro Aufruf
  _pruefung.md                         Prüfung gegen den Textlayer (Zahlen) und BE-Summe
"""
from __future__ import annotations

import argparse
import base64
import csv
import datetime as dt
import json
import os
import re
import sys
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import pymupdf
import requests
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
PROMPT_VERSION = "transkription_v2"
_lock = threading.Lock()


# --------------------------------------------------------------------------- Modellaufruf

class ModellFehler(RuntimeError):
    pass


def aufrufen(m: dict, system: str, text: str, bild: bytes | None, max_tokens: int) -> dict:
    """Ein Aufruf; gibt {text, input_tokens, output_tokens, stop} zurück. Wiederholt bei 429/5xx."""
    key = os.environ.get(m["api_key_env"])
    if not key:
        raise ModellFehler(f"Umgebungsvariable {m['api_key_env']} fehlt (.env)")
    for versuch in range(6):
        try:
            if m["provider"] == "bedrock_converse":
                return _converse(m, key, system, text, bild, max_tokens)
            if m["provider"] == "bedrock_mantle":
                return _mantle(m, key, system, text, bild, max_tokens)
            raise ModellFehler(f"unbekannter Provider {m['provider']}")
        except _Nochmal as e:
            warte = min(60, 2 ** versuch * 2)
            print(f"    … {e} – neuer Versuch in {warte}s", file=sys.stderr)
            time.sleep(warte)
    raise ModellFehler("zu viele Fehlversuche")


class _Nochmal(Exception):
    pass


def _post(url: str, key: str, body: dict) -> dict:
    try:
        r = requests.post(url, headers={"Authorization": f"Bearer {key}"}, json=body, timeout=600)
    except requests.RequestException as e:
        raise _Nochmal(f"Netzwerkfehler: {e}") from e
    if r.status_code in (408, 429) or r.status_code >= 500:
        raise _Nochmal(f"HTTP {r.status_code}: {r.text[:200]}")
    if r.status_code >= 400:
        raise ModellFehler(f"HTTP {r.status_code}: {r.text[:800]}")
    return r.json()


def _converse(m, key, system, text, bild, max_tokens):
    content = []
    if bild:
        content.append({"image": {"format": "jpeg", "source": {"bytes": base64.b64encode(bild).decode()}}})
    if m.get("system_in_user"):
        text = f"{system}\n\n---\n\n{text}"
    content.append({"text": text})
    body = {"messages": [{"role": "user", "content": content}],
            "inferenceConfig": {"maxTokens": max_tokens, "temperature": m.get("temperature", 0)}}
    if not m.get("system_in_user"):
        body["system"] = [{"text": system}]
    if m.get("extra"):
        body["additionalModelRequestFields"] = m["extra"]
    url = f"https://bedrock-runtime.{m['region']}.amazonaws.com/model/{quote(m['model'], safe='')}/converse"
    d = _post(url, key, body)
    blocks = ((d.get("output") or {}).get("message") or {}).get("content") or []
    out = "".join(b.get("text", "") for b in blocks)   # reasoningContent fällt weg
    u = d.get("usage") or {}
    return {"text": _ohne_denken(out), "input_tokens": u.get("inputTokens"), "output_tokens": u.get("outputTokens"),
            "stop": d.get("stopReason")}


def _mantle(m, key, system, text, bild, max_tokens):
    content = [{"type": "text", "text": text}]
    if bild:
        content.insert(0, {"type": "image_url",
                           "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(bild).decode()}})
    body = {"model": m["model"], "max_tokens": max_tokens, "temperature": m.get("temperature", 0),
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}],
            **(m.get("extra") or {})}
    d = _post(f"https://bedrock-mantle.{m['region']}.api.aws/openai/v1/chat/completions", key, body)
    ch = (d.get("choices") or [{}])[0]
    u = d.get("usage") or {}
    return {"text": _ohne_denken((ch.get("message") or {}).get("content") or ""),
            "input_tokens": u.get("prompt_tokens"), "output_tokens": u.get("completion_tokens"),
            "stop": ch.get("finish_reason")}


def _ohne_denken(t: str) -> str:
    return re.sub(r"<(think|thinking|reasoning)>.*?</\1>", "", t, flags=re.S).strip()


def _abgeschnitten(stop: str | None) -> bool:
    return stop in ("max_tokens", "length")


# --------------------------------------------------------------------------- PDF

def pdf_dateien(e: dict) -> list[tuple[str, Path]]:
    """[(Bezeichnung, Pfad)] – IQB: ein PDF; ISB: Aufgaben- und Lösungs-PDF."""
    out = [("Aufgaben" if e.get("reference_local_path") else "PDF", ROOT / e["local_path"])]
    if e.get("reference_local_path"):
        out.append(("Loesungen", ROOT / e["reference_local_path"]))
    return out


def seiten(e: dict, dpi: int, qualitaet: int):
    """liefert (datei, nr, jpeg_bytes, textlayer)"""
    for name, pfad in pdf_dateien(e):
        with pymupdf.open(pfad) as doc:
            for i, page in enumerate(doc, 1):
                pix = page.get_pixmap(dpi=dpi)
                yield name, i, pix.tobytes("jpeg", jpg_quality=qualitaet), page.get_text()


# --------------------------------------------------------------------------- Prüfung

ZAHL = re.compile(r"\d+")
MARKER = re.compile(r"\[(BE|Z\.)\s*:?\s*\d+\]")


def zahlen(t: str) -> Counter:
    return Counter(ZAHL.findall(t))


def recall(soll: Counter, ist: Counter) -> tuple[float, list[str]]:
    fehlt = soll - ist
    n = sum(soll.values())
    return (1 - sum(fehlt.values()) / n if n else 1.0), sorted(fehlt.elements(), key=lambda z: (len(z), z))


# --------------------------------------------------------------------------- Ablauf

def log_aufruf(pfad: Path, modell: str, m: dict, task: str, stufe: str, res: dict, sek: float):
    kosten = ((res["input_tokens"] or 0) * m["preis_input"] + (res["output_tokens"] or 0) * m["preis_output"]) / 1e6
    with _lock:
        neu = not pfad.exists()
        with pfad.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if neu:
                w.writerow(["zeit", "modell", "task_id", "stufe", "input_tokens", "output_tokens", "stop", "sekunden", "kosten_usd"])
            w.writerow([dt.datetime.now().isoformat(timespec="seconds"), modell, task, stufe, res["input_tokens"],
                        res["output_tokens"], res["stop"], f"{sek:.1f}", f"{kosten:.5f}"])


def stufe1(e, modell, m, cfg, ordner: Path, neu: bool) -> list[tuple[str, int, str, str]]:
    """gibt [(datei, nr, abschrift, textlayer)] zurück"""
    system = (ROOT / cfg["prompts"]["seite"]).read_text(encoding="utf-8")
    alle = list(seiten(e, cfg["bild"]["dpi"], cfg["bild"]["jpeg_qualitaet"]))
    ergebnis: dict[tuple[str, int], str] = {}

    def eine(s):
        datei, nr, jpeg, layer = s
        ziel = ordner / f"seite_{datei}_{nr:02d}.md"
        if ziel.exists() and not neu:
            return (datei, nr), ziel.read_text(encoding="utf-8")
        text = (f"Seite {nr} der Datei „{datei}“ ({e['subject']}, {e.get('year') or 'Beispielaufgabe'}).\n\n"
                f"Textlayer dieser Seite (Formeln darin oft zerfallen):\n<<<\n{layer}\n>>>\n\n"
                "Schreibe die Seite nach den Regeln ab.")
        t0 = time.time()
        res = aufrufen(m, system, text, jpeg, m["max_tokens_seite"])
        log_aufruf(ordner.parent / "_aufrufe.csv", modell, m, e["task_id"], f"seite {datei} {nr}", res, time.time() - t0)
        if _abgeschnitten(res["stop"]):
            print(f"    ! {datei} S. {nr}: Ausgabe abgeschnitten ({res['stop']})", file=sys.stderr)
        ziel.write_text(res["text"], encoding="utf-8")
        return (datei, nr), res["text"]

    with ThreadPoolExecutor(cfg.get("parallel", 4)) as ex:
        for k, t in ex.map(eine, alle):
            ergebnis[k] = t
    print(f"  Stufe 1: {len(alle)} Seiten")
    return [(d, n, ergebnis[(d, n)], layer) for d, n, _, layer in alle]


BLOCK = {"KONTEXT": "kontext", "ZWISCHENTEXT": "zwischentext", "AUFGABENTEXT": "aufgabe",
         "ERWARTUNGSHORIZONT": "erwartungshorizont", "EH_ZUSATZ": "eh_zusatz", "UNSICHER": "unsicher"}
WERT = {"BE": "be", "GEWICHTUNG": "gewichtung_prozent", "ABBILDUNG_NOETIG": "abbildung_noetig",
        "ABBILDUNG_IN_LOESUNG": "abbildung_in_loesung", "WAHLAUFGABE": "wahlaufgabe"}


def _zahl(v: str):
    v = v.strip().replace(",", ".").rstrip("%").strip()
    if not v or v.lower() in ("null", "none", "-", "–"):
        return None
    f = float(v)
    return int(f) if f.is_integer() else f


def marker_lesen(text: str) -> dict:
    """Stufe-2-Antwort (@@-Marker) → {"be_summe_laut_pdf", "aufgaben": [{nr, kontext, teilaufgaben: [...]}]}.
    Kein JSON, damit LaTeX-Backslashes nicht escapt werden müssen."""
    daten: dict = {"be_summe_laut_pdf": None, "aufgaben": []}
    aufgabe = teil = None
    feld: tuple[dict, str] | None = None
    puffer: list[str] = []

    def schliessen():
        nonlocal feld, puffer
        if feld:
            ziel, key = feld
            inhalt = "\n".join(puffer).strip("\n")
            ziel[key] = [z[2:].strip() if z.startswith("- ") else z.strip() for z in inhalt.splitlines() if z.strip()] \
                if key == "unsicher" else inhalt
        feld, puffer = None, []

    for zeile in text.replace("\r\n", "\n").split("\n"):
        m = re.match(r"^@@([A-Z_]+)\s*(.*)$", zeile.strip()) if zeile.lstrip().startswith("@@") else None
        if not m:
            if feld:
                puffer.append(zeile)
            continue
        tag, wert = m.group(1), m.group(2).strip()
        schliessen()
        if tag == "ENDE":
            break
        if tag == "BE_SUMME":
            daten["be_summe_laut_pdf"] = _zahl(wert)
        elif tag == "AUFGABE":
            aufgabe = {"nr": wert, "kontext": "", "teilaufgaben": []}
            daten["aufgaben"].append(aufgabe)
            teil = None
        elif tag == "TEIL":
            if aufgabe is None:
                raise ValueError(f"@@TEIL {wert} vor dem ersten @@AUFGABE")
            teil = {"teil": wert}
            aufgabe["teilaufgaben"].append(teil)
        elif tag in WERT:
            if teil is None:
                raise ValueError(f"@@{tag} ohne @@TEIL")
            teil[WERT[tag]] = _zahl(wert) if tag in ("BE", "GEWICHTUNG") else wert.lower() in ("ja", "true", "1")
        elif tag in BLOCK:
            ziel = aufgabe if tag == "KONTEXT" else teil
            if ziel is None:
                raise ValueError(f"@@{tag} an falscher Stelle")
            feld = (ziel, BLOCK[tag])
        else:
            raise ValueError(f"unbekannter Marker @@{tag}")
    schliessen()
    if not daten["aufgaben"] and "@@ENDE" not in text:
        raise ValueError("keine @@AUFGABE in der Antwort")
    return daten


def stufe2(e, modell, m, cfg, ordner: Path, abschrift, neu: bool) -> dict:
    roh = ordner / "struktur.txt"
    if roh.exists() and not neu:
        return marker_lesen(roh.read_text(encoding="utf-8"))
    system = (ROOT / cfg["prompts"]["struktur"]).read_text(encoding="utf-8")
    meta = {k: e.get(k) for k in ("task_id", "source", "subject", "year", "niveau", "title")}
    teile = [f"=== {d} Seite {n} ===\n{t}" for d, n, t, _ in abschrift]
    text = f"Metadaten: {json.dumps(meta, ensure_ascii=False)}\n\n" + "\n\n".join(teile)
    t0 = time.time()
    res = aufrufen(m, system, text, None, m["max_tokens_struktur"])
    log_aufruf(ordner.parent / "_aufrufe.csv", modell, m, e["task_id"], "struktur", res, time.time() - t0)
    if _abgeschnitten(res["stop"]):
        (ordner / "struktur_abgeschnitten.txt").write_text(res["text"], encoding="utf-8")
        raise ModellFehler(f"Struktur abgeschnitten ({res['stop']}) – max_tokens_struktur erhöhen")
    daten = marker_lesen(res["text"])      # Fehler hier → Antwort nicht speichern, nächster Lauf fragt neu
    roh.write_text(res["text"], encoding="utf-8")
    (ordner / "struktur.json").write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"  Stufe 2: {sum(len(a.get('teilaufgaben', [])) for a in daten.get('aufgaben', []))} Teilaufgaben")
    return daten


def zeilen(e: dict, daten: dict, modell_name: str) -> list[dict]:
    """Struktur → eine Zeile pro Teilaufgabe im Schema von data/transcribed/"""
    out = []
    for a in daten.get("aufgaben", []):
        zwischen = []
        for t in a.get("teilaufgaben", []):
            if t.get("zwischentext"):
                zwischen.append(t["zwischentext"])
            kontext = "\n\n".join(x for x in [a.get("kontext", ""), *zwischen] if x)
            out.append({
                "id": f"{e['task_id']}/{a['nr']}-{t['teil']}",
                "fach": e["subject"], "jahr": e.get("year"), "niveau": e.get("niveau"), "quelle": e["source"],
                "quelle_url": e["url"],
                "kontext": kontext, "aufgabe": t.get("aufgabe", ""), "erwartungshorizont": t.get("erwartungshorizont", ""),
                "eh_zusatz": t.get("eh_zusatz", ""),
                "max_punkte": t.get("be"), "gewichtung_prozent": t.get("gewichtung_prozent"),
                "abbildung_noetig": bool(t.get("abbildung_noetig")),
                "abbildung_in_loesung": bool(t.get("abbildung_in_loesung")),
                "wahlaufgabe": bool(t.get("wahlaufgabe")),
                "unsicher": t.get("unsicher") or [],
                "transkription": {"modell": modell_name, "datum": dt.date.today().isoformat(), "prompt": PROMPT_VERSION},
            })
    return out


def pruefen(e, abschrift, daten, rows) -> list[str]:
    """Zeile für _pruefung.md: Zahlen Textlayer → Seitenabschrift, Seitenabschrift → Teilaufgaben, BE-Summe."""
    s1 = [recall(zahlen(layer), zahlen(t)) for _, _, t, layer in abschrift]
    schwach = [f"{d} S.{n} ({r:.0%})" for (d, n, _, _), (r, _) in zip(abschrift, s1) if r < 0.9]
    seiten_text = MARKER.sub("", "\n".join(t for _, _, t, _ in abschrift))
    gegliedert = "\n".join(
        [a.get("kontext", "") for a in daten.get("aufgaben", [])]
        + [t.get(k) or "" for a in daten.get("aufgaben", []) for t in a.get("teilaufgaben", [])
           for k in ("zwischentext", "aufgabe", "erwartungshorizont", "eh_zusatz")])
    r2, fehlt2 = recall(zahlen(seiten_text), zahlen(gegliedert))
    soll_r1 = sum(sum(zahlen(layer).values()) for *_, layer in abschrift)
    ist_r1 = sum(r * sum(zahlen(layer).values()) for (r, _), (*_, layer) in zip(s1, abschrift))
    be = [r["max_punkte"] for r in rows if r["max_punkte"] is not None]
    soll_be = daten.get("be_summe_laut_pdf")
    be_ok = "n/a" if not be else (f"{sum(be)} = {soll_be}" if soll_be == sum(be) else f"**{sum(be)} ≠ {soll_be}**")
    return [e["task_id"], str(len(rows)), f"{ist_r1 / soll_r1:.1%}" if soll_r1 else "n/a",
            ", ".join(schwach) or "–", f"{r2:.1%}", " ".join(fehlt2[:15]) or "–", be_ok,
            str(sum(len(r["unsicher"]) for r in rows))]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--modell", required=True, help="Schlüssel unter modelle: in configs/transkription.yaml")
    ap.add_argument("--config", type=Path, default=ROOT / "configs/transkription.yaml")
    ap.add_argument("--tasks", help="kommagetrennte task_ids (Standard: testfaelle aus der Config)")
    ap.add_argument("--neu", action="store_true", help="vorhandene Seiten/Strukturen neu erzeugen")
    ap.add_argument("--nur-seiten", action="store_true", help="nur Stufe 1")
    args = ap.parse_args(argv)

    load_dotenv(ROOT / ".env")
    cfg = yaml.safe_load(args.config.read_text(encoding="utf-8"))
    m = cfg["modelle"][args.modell]
    katalog = {e["task_id"]: e for e in map(json.loads, (ROOT / "data/processed/catalog.jsonl").open(encoding="utf-8"))}
    tasks = args.tasks.split(",") if args.tasks else cfg["testfaelle"]
    basis = ROOT / cfg["ausgabe"] / args.modell
    basis.mkdir(parents=True, exist_ok=True)

    pruef = []
    for tid in tasks:
        e = katalog[tid]
        print(f"{tid}  ({m['name']})")
        ordner = basis / tid
        ordner.mkdir(exist_ok=True)
        try:
            abschrift = stufe1(e, args.modell, m, cfg, ordner, args.neu)
            if args.nur_seiten:
                continue
            daten = stufe2(e, args.modell, m, cfg, ordner, abschrift, args.neu)
        except (ModellFehler, ValueError) as err:
            print(f"  FEHLER: {err}", file=sys.stderr)
            pruef.append([tid, "–", "–", "–", "–", "–", "–", f"FEHLER: {str(err)[:80]}"])
            continue
        rows = zeilen(e, daten, f"{m['name']} ({m['model']})")
        (basis / f"{tid}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                           encoding="utf-8")
        pruef.append(pruefen(e, abschrift, daten, rows))

    if pruef:
        kopf = ["task_id", "Teilaufgaben", "Zahlen Textlayer → Seiten", "Seiten < 90 %",
                "Zahlen Seiten → Teilaufgaben", "fehlende Zahlen (Auszug)", "BE-Summe", "unsicher"]
        md = [f"# Prüfung {m['name']} – {dt.date.today()}", "", "| " + " | ".join(kopf) + " |",
              "|" + "---|" * len(kopf), *["| " + " | ".join(p) + " |" for p in pruef], "",
              "- Zahlen Textlayer → Seiten: Anteil der Zahlen aus dem Textlayer, die in der Seitenabschrift vorkommen "
              "(Seitenzahlen und Zeilennummern zählen mit, 100 % ist daher nicht zu erwarten).",
              "- Zahlen Seiten → Teilaufgaben: Anteil der Zahlen aus den Seitenabschriften, die nach der Gliederung "
              "noch in einer Teilaufgabe stehen. Fehlt hier viel, hat Stufe 2 Text verloren."]
        (basis / "_pruefung.md").write_text("\n".join(md) + "\n", encoding="utf-8")
        print(f"Prüfung → {basis / '_pruefung.md'}")
    kosten = basis / "_aufrufe.csv"
    if kosten.exists():
        summe = sum(float(r["kosten_usd"]) for r in csv.DictReader(kosten.open(encoding="utf-8")))
        print(f"Kosten bisher ({args.modell}): {summe:.4f} $  → {kosten}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
