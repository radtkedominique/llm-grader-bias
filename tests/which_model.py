"""Welche Bedrock-Textmodelle kann ich wirklich aufrufen? Testet jede Modell-/Profil-ID mit 5 Tokens.

    python tests/which_model.py                # alle Anbieter
    python tests/which_model.py moonshot qwen  # nur IDs, die einen der Teilstrings enthalten
    python tests/which_model.py --alle         # auch gesperrte/fehlerhafte Zeilen anzeigen
"""
import os
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutTimeout

import boto3
from botocore.config import Config
from dotenv import load_dotenv

load_dotenv()
ALLE = "--alle" in sys.argv
LIMIT = 20  # Sekunden pro Modell
FILTER = tuple(a for a in sys.argv[1:] if not a.startswith("--"))
KEYS = {  # Key-Variable -> Region
    "AWS_BEDROCK": "eu-north-1",
    "AWS_BEDROCK_CENTRAL_API_KEY": "eu-central-1",
    "AWS_BEDROCK_WEST_API_KEY": "eu-west-1",
}


def status_of(runtime, model_id):
    try:
        runtime.converse(modelId=model_id, messages=[{"role": "user", "content": [{"text": "Hi"}]}],
                         inferenceConfig={"maxTokens": 5})
        return "OK"
    except Exception as e:  # noqa: BLE001
        msg = str(e)
        if "service control policy" in msg:
            return "GESPERRT (SCP)"
        if "AccessDenied" in msg:
            return "kein Zugriff (Model access / IAM)"
        if "on-demand throughput" in msg or "inference profile" in msg:
            return "nur via Inference-Profil"
        if "ValidationException" in msg:
            return "andere API nötig? " + msg[:60]
        return "FEHLER: " + msg[:80]


ok = defaultdict(list)  # Modell-ID -> Regionen
for key, region in KEYS.items():
    if not os.environ.get(key):
        continue
    print(f"\n=== {key} / {region}", flush=True)
    os.environ["AWS_BEARER_TOKEN_BEDROCK"] = os.environ[key]
    bedrock = boto3.client("bedrock", region_name=region)
    runtime = boto3.client("bedrock-runtime", region_name=region,
                           config=Config(connect_timeout=10, read_timeout=30, retries={"max_attempts": 1}))
    ids = {m["modelId"] for m in bedrock.list_foundation_models(byOutputModality="TEXT")["modelSummaries"]
           if "ON_DEMAND" in m.get("inferenceTypesSupported", []) or "INFERENCE_PROFILE" in m.get("inferenceTypesSupported", [])}
    ids |= {p["inferenceProfileId"] for p in bedrock.list_inference_profiles(maxResults=1000)["inferenceProfileSummaries"]}
    ids = sorted(i for i in ids if not FILTER or any(f in i for f in FILTER))
    # parallel, mit harter Zeitgrenze pro Modell (manche Modelle hängen trotz read_timeout)
    pool = ThreadPoolExecutor(max_workers=8)
    futs = {mid: pool.submit(status_of, runtime, mid) for mid in ids}
    for n, (mid, f) in enumerate(futs.items(), 1):
        st = None
        for sec in range(LIMIT):
            print(f"\r\033[K   [{n}/{len(futs)}] {sec:2d}s … {mid}", end="", flush=True)
            try:
                st = f.result(timeout=1)
                break
            except FutTimeout:
                pass
        if st is None:
            st = f"TIMEOUT ({LIMIT} s)"
        if "Read timeout" in st or "timed out" in st:
            st = "TIMEOUT"
        if st == "OK":
            ok[mid].append(region)
        if st == "OK" or ALLE:
            print(f"\r\033[K{st:35} {mid}", flush=True)
    print("\r\033[K", end="", flush=True)
    pool.shutdown(wait=False, cancel_futures=True)

print("\n=== Aufrufbar (Modell → Regionen), nach Anbieter")
def anbieter(i):
    t = i.split(".")
    return t[1] if t[0] in {"eu", "us", "apac", "global", "in", "jp", "au"} and len(t) > 2 else t[0]


for mid in sorted(ok, key=lambda i: (anbieter(i), i)):
    print(f"{anbieter(mid):12} {mid:55} {', '.join(ok[mid])}")

os._exit(0)  # hängende Threads nicht abwarten
