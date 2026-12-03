"""Misst die Latenz eines Modells am LiteLLM-Proxy mehrmals und zeigt, was der Proxy dazu meldet.

    uv run python scripts/latency_probe.py gpt-6.1-terra gpt-6-luna --n 3
"""
import argparse
import os
import time

import openai
from dotenv import load_dotenv

load_dotenv()
ap = argparse.ArgumentParser()
ap.add_argument("models", nargs="+")
ap.add_argument("--n", type=int, default=3)
args = ap.parse_args()

client = openai.OpenAI(api_key=os.environ["HAI_PROXY_KEY"], base_url="https://litellm.dev.haufe.ai/v1")
msgs = [{"role": "user", "content": "Antworte nur mit: OK"}]

for model in args.models:
    for i in range(args.n):
        t0 = time.monotonic()
        raw = client.chat.completions.with_raw_response.create(model=model, messages=msgs, max_completion_tokens=200)
        dt = time.monotonic() - t0
        r = raw.parse()
        h = {k: v for k, v in raw.headers.items() if k.startswith("x-litellm") and any(
            w in k for w in ("retries", "fallbacks", "duration", "model-id", "api-base", "model-group"))}
        u = r.usage
        rt = getattr(getattr(u, "completion_tokens_details", None), "reasoning_tokens", None)
        print(f"{model:18} #{i+1}  {dt:6.1f}s  out={u.completion_tokens} (reasoning={rt})  reported={r.model}")
        for k, v in sorted(h.items()):
            print(f"{'':22}{k}: {v}")
