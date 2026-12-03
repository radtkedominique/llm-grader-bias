"""Testet alle API-Keys aus .env mit einem Mini-Aufruf (Keys werden nicht ausgegeben).

    python scripts/test_keys.py
"""
import json
import urllib.error
import urllib.parse
import urllib.request

from llm_grader_bias.llm import load_env
import os

BEDROCK = {  # Key-Variable -> (Region, Testmodell)
    "AWS_BEDROCK": ("eu-north-1", "eu.anthropic.claude-haiku-5-5"),
    "AWS_BEDROCK_CENTRAL_API_KEY": ("eu-central-1", "eu.anthropic.claude-haiku-5-5"),
    "AWS_BEDROCK_WEST_API_KEY": ("eu-west-1", "eu.anthropic.claude-haiku-5-5"),
}
LITELLM = ("HAI_PROXY_KEY", "https://litellm.dev.haufe.ai/v1/models")


def req(url, key, body=None):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body else None,
                               headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            return resp.status, resp.read().decode()[:200]
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:200]
    except Exception as e:  # noqa: BLE001
        return None, str(e)[:200]


def main():
    load_env()
    for var, (region, model) in BEDROCK.items():
        key = os.environ.get(var)
        if not key:
            print(f"-- {var:30} nicht in .env"); continue
        url = f"https://bedrock-runtime.{region}.amazonaws.com/model/{urllib.parse.quote(model, safe='')}/converse"
        code, txt = req(url, key, {"messages": [{"role": "user", "content": [{"text": "Sag ok"}]}],
                                   "inferenceConfig": {"maxTokens": 5}})
        print(f"{'OK' if code == 200 else '!!'} {var:30} {region:13} {model:32} HTTP {code} {'' if code == 200 else txt}")
    var, url = LITELLM
    key = os.environ.get(var)
    if key:
        code, txt = req(url, key)
        print(f"{'OK' if code == 200 else '!!'} {var:30} {'litellm':13} {'GET /v1/models':32} HTTP {code} {'' if code == 200 else txt}")


if __name__ == "__main__":
    import urllib.parse  # noqa: F401
    main()
