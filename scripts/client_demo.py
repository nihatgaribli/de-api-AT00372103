"""Calls the running API over HTTP (requests), step by step, and prints what it gets.

    uvicorn app.main:app --port 8000      # in another terminal
    python scripts/client_demo.py read    # GET endpoints
    python scripts/client_demo.py write   # POST / PUT twice / PATCH / DELETE, and the errors
"""
import json
import os
import sys

import requests

# 127.0.0.1, not localhost: on Windows 'localhost' tries IPv6 first and costs ~2 s per request.
BASE = os.environ.get("API_URL", "http://127.0.0.1:8000")
KEY = {"X-API-Key": os.environ.get("API_KEY", "dev-key-372103")}


def show(method: str, path: str, **kw) -> requests.Response:
    r = requests.request(method, BASE + path, timeout=5, **kw)
    took = r.headers.get("X-Process-Time-ms", "?")
    print(f"\n>>> {method} {path} {kw.get('params') or kw.get('json') or ''}".rstrip())
    print(f"<<< {r.status_code} ({took} ms)")
    if r.content:   # one JSON object per line, so a whole run fits on one screen
        body = r.json()
        if isinstance(body, dict) and "items" in body:   # a page: metadata, then the rows
            items = body.pop("items")
            print("   ", dumps(body))
            for it in items[:5]:
                print("     ", dumps(it))
        elif isinstance(body, list):
            for it in body:
                print("   ", dumps(it))
        else:
            print("   ", dumps(body))
    return r


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def read() -> None:
    show("GET", "/health")
    show("GET", "/stations")
    show("GET", "/readings", params={"station_id": 4, "sensor": "pm25", "from": "2026-12-03",
                                     "to": "2026-12-03", "limit": 5})
    show("GET", "/stats/daily", params={"sensor": "pm25", "from": "2026-12-01", "to": "2026-12-01"})
    show("GET", "/stats/ranking", params={"sensor": "pm25"})


def write() -> None:
    body = {"station_id": 4, "sensor": "pm25", "value": 18.4, "measured_at": "2026-12-08T10:00:00Z"}
    show("POST", "/readings", json=body)                       # no key -> 401
    r = show("POST", "/readings", json=body, headers=KEY)      # 201 (or 409 if already there)
    show("POST", "/readings", json=body, headers=KEY)          # same again -> 409
    show("PUT", "/readings", json={**body, "value": 21.0}, headers=KEY)   # upsert -> 200
    show("PUT", "/readings", json={**body, "value": 21.0}, headers=KEY)   # again: still one row
    show("POST", "/readings", json={**body, "sensor": "humidity", "value": 150}, headers=KEY)  # 422
    rid = r.json().get("reading_id") if r.status_code == 201 else None
    if rid:
        show("PATCH", f"/readings/{rid}", json={"value": 19.9}, headers=KEY)
        show("DELETE", f"/readings/{rid}", headers=KEY)
        show("GET", f"/readings/{rid}")                        # 404
    show("GET", "/health")


if __name__ == "__main__":
    {"read": read, "write": write}[sys.argv[1] if len(sys.argv) > 1 else "read"]()
