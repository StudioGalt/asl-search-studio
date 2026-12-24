"""
Standalone Sign-Speak IRIS 5 REST Smoke Test (uses Python stdlib only).

Usage (PowerShell):
  $env:SIGN_SPEAK_API_KEY="your_key_here"
  python backend/scripts/smoke_test_sign_speak.py --url "https://example.com/short-asl.mp4" --model iris.5.glimpse

What it does:
  1. Sends POST /v1/sign/translations with your short test video URL (or local file via base64).
  2. Polls GET /v1/sign/translations/{job_id} until completed/failed.
  3. Saves the exact raw JSON response to backend/data/last_smoke_test.json so we can verify
     all field names (timestamps, segments, confidence) against our normalizer.
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
OUT_PATH = BACKEND_DIR / "data" / "last_smoke_test.json"


def load_env_file(env_path: Path) -> None:
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def request_json(method: str, url: str, api_key: str, body: dict | None = None) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(raw)
        except Exception:
            parsed = {"raw_error": raw}
        return err.code, parsed


def main() -> int:
    load_env_file(BACKEND_DIR / ".env")

    parser = argparse.ArgumentParser(description="Smoke test Sign-Speak /v1/sign/translations")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--url", help="Public URL to a short (5-15s) ASL video clip")
    group.add_argument("--file", help="Path to a local short (5-15s) ASL video clip (tests inline base64)")
    parser.add_argument("--model", default="iris.5.glimpse", help="IRIS 5 model tier (default: iris.5.glimpse)")
    parser.add_argument("--base-url", default=os.getenv("SIGN_SPEAK_BASE_URL", "https://api.sign-speak.com"))
    parser.add_argument("--max-wait", type=int, default=60, help="Max polling seconds")
    args = parser.parse_args()

    api_key = os.getenv("SIGN_SPEAK_API_KEY", "").strip()
    if not api_key:
        print("ERROR: SIGN_SPEAK_API_KEY is missing. Set it in backend/.env or environment.", file=sys.stderr)
        return 1

    base = args.base_url.rstrip("/")
    if args.url:
        input_obj = {"url": args.url}
    else:
        fp = Path(args.file)
        if not fp.exists():
            print(f"ERROR: File not found: {fp}", file=sys.stderr)
            return 1
        mime, _ = mimetypes.guess_type(str(fp))
        input_obj = {
            "data": base64.b64encode(fp.read_bytes()).decode("ascii"),
            "mime_type": mime or "video/mp4",
        }

    payload = {
        "model": args.model,
        "input": input_obj,
        "sign_language": "ase",
        "language": "en",
    }

    print(f"POST {base}/v1/sign/translations  (model={args.model})")
    status, data = request_json("POST", f"{base}/v1/sign/translations", api_key, payload)
    print(f"Initial HTTP {status}")
    print(json.dumps(data, indent=2)[:1200])

    history = [{"step": "submit", "http_status": status, "response": data}]
    if status >= 400:
        OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
        OUT_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(f"\nSaved error details to {OUT_PATH}")
        return 2

    job_id = data.get("job_id") or data.get("id") or data.get("request_id")
    cur_status = str(data.get("status", "")).lower()

    if job_id and cur_status not in {"completed", "complete", "succeeded", "done", "failed"}:
        deadline = time.time() + args.max_wait
        while time.time() < deadline:
            time.sleep(2.0)
            p_status, p_data = request_json("GET", f"{base}/v1/sign/translations/{job_id}", api_key)
            cur_status = str(p_data.get("status", "")).lower()
            print(f"Poll job {job_id}: HTTP {p_status}, status={cur_status}")
            history.append({"step": "poll", "http_status": p_status, "response": p_data})
            if p_status >= 400 or cur_status in {"completed", "complete", "succeeded", "done", "failed", "error"}:
                print("\nFinal payload:")
                print(json.dumps(p_data, indent=2)[:2000])
                break

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(history, indent=2), encoding="utf-8")
    print(f"\nSaved full trace to {OUT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
