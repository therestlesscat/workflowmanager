#!/usr/bin/env python3
"""
sora_fetch_simple.py — Download Sora videos by task/job ID (OpenAI only)

Setup:
  1) Place this script somewhere on disk.
  2) In the same folder, create OPENAI_API_KEY.txt containing your OpenAI API key.

Run:
  > python sora_fetch_simple.py
  Enter one or more task IDs (comma-separated): 123abc, 456def

Notes:
  - Polls each job until it's ready (up to 30 minutes by default).
  - Saves MP4/MOV files into the SAME folder as this script.
  - Supports resume if a partial .part file exists.
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

# ----------------- Config -----------------

OPENAI_API_BASE = "https://api.openai.com"
API_KEY_FILENAME = "OPENAI_API_KEY.txt"
SUCCESS_STATES = {"succeeded", "completed", "ready", "done"}
FAIL_STATES = {"failed", "error", "canceled", "cancelled"}

POLL_INTERVAL_SECONDS = 5.0
MAX_WAIT_SECONDS = 30 * 60  # 30 minutes
CHUNK_BYTES = 1024 * 256

VIDEO_EXT_RE = re.compile(r"\.(mp4|mov)(\?|#|$)", re.IGNORECASE)

# ----------------- Helpers -----------------

def script_dir() -> Path:
    return Path(__file__).resolve().parent

def load_api_key() -> str:
    key_path = script_dir() / API_KEY_FILENAME
    if not key_path.exists():
        print(f"[ERROR] {API_KEY_FILENAME} not found next to the script.\n"
              f"Create it and paste your API key inside.", file=sys.stderr)
        sys.exit(1)
    key = key_path.read_text(encoding="utf-8").strip()
    if not key or not key.startswith("sk-"):
        print(f"[ERROR] API key in {API_KEY_FILENAME} looks invalid.", file=sys.stderr)
        sys.exit(1)
    return key

def prompt_job_ids() -> List[str]:
    s = input("Enter one or more task IDs (comma-separated): ").strip()
    ids = [x.strip() for x in s.split(",") if x.strip()]
    if not ids:
        print("[ERROR] No task IDs provided.", file=sys.stderr)
        sys.exit(2)
    # de-dup while preserving order
    seen, out = set(), []
    for jid in ids:
        if jid not in seen:
            out.append(jid); seen.add(jid)
    return out

def guess_filename(job_id: str, url: str, index: int) -> str:
    # Try to use the last path segment; fall back to job_id_index.mp4
    try:
        name = url.split("?")[0].rstrip("/").split("/")[-1]
    except Exception:
        name = ""
    if not name or not VIDEO_EXT_RE.search(name):
        name = f"{job_id}_{index:02d}.mp4"
    return name

def collect_urls(obj: Any, acc: List[str]):
    """Recursively collect any URLs ending with .mp4/.mov from the JSON."""
    if isinstance(obj, dict):
        for v in obj.values():
            collect_urls(v, acc)
    elif isinstance(obj, list):
        for v in obj:
            collect_urls(v, acc)
    elif isinstance(obj, str):
        if obj.startswith("http") and VIDEO_EXT_RE.search(obj):
            acc.append(obj)

def find_video_urls(job_json: Dict[str, Any]) -> List[str]:
    urls: List[str] = []
    collect_urls(job_json, urls)
    # De-dup preserve order
    seen, out = set(), []
    for u in urls:
        if u not in seen:
            out.append(u); seen.add(u)
    return out

# ----------------- OpenAI job access -----------------

def get_job(api_key: str, job_id: str) -> Tuple[str, Dict[str, Any]]:
    """Try common OpenAI paths for video jobs and return (url, json)."""
    headers = {"Authorization": f"Bearer {api_key}"}
    # Primary guess
    url1 = f"{OPENAI_API_BASE}/v1/videos/{job_id}"
    r = requests.get(url1, headers=headers, timeout=60)
    if r.status_code == 200:
        return url1, r.json()
    # Fallback guess used in some deployments
    url2 = f"{OPENAI_API_BASE}/v1/video/generations/{job_id}"
    r2 = requests.get(url2, headers=headers, timeout=60)
    r2.raise_for_status()
    return url2, r2.json()

def poll_until_ready(api_key: str, job_id: str) -> Dict[str, Any]:
    start = time.time()
    last_status = None
    while True:
        _, data = get_job(api_key, job_id)
        status = (
            (data.get("status") or data.get("state") or "unknown")
            if isinstance(data, dict) else "unknown"
        ).lower()

        if status != last_status:
            print(f"[{job_id}] status = {status}")
            last_status = status

        if status in SUCCESS_STATES:
            return data
        if status in FAIL_STATES:
            raise RuntimeError(f"Job {job_id} ended with status: {status}")

        if time.time() - start > MAX_WAIT_SECONDS:
            raise TimeoutError(f"Timed out waiting for job {job_id} (last status: {status})")

        time.sleep(POLL_INTERVAL_SECONDS)

# ----------------- Download -----------------

def download_with_resume(url: str, out_path: Path):
    tmp = out_path.with_suffix(out_path.suffix + ".part")
    existing = tmp.stat().st_size if tmp.exists() else 0
    headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}

    with requests.get(url, headers=headers, stream=True, timeout=120) as r:
        if r.status_code == 416:  # already complete / range past end
            if tmp.exists():
                tmp.rename(out_path)
            return
        r.raise_for_status()
        total = existing + int(r.headers.get("Content-Length", "0") or 0)
        downloaded = existing

        with open(tmp, "ab") as f:
            for chunk in r.iter_content(chunk_size=CHUNK_BYTES):
                if not chunk:
                    continue
                f.write(chunk)
                downloaded += len(chunk)
                # simple progress
                print(f"\rSaving {out_path.name}: {downloaded}/{total or '?'} bytes", end="", flush=True)
    tmp.rename(out_path)
    print()  # newline after progress

# ----------------- Main -----------------

def main():
    api_key = load_api_key()
    job_ids = prompt_job_ids()
    out_dir = script_dir()  # same folder as script

    for jid in job_ids:
        try:
            data = poll_until_ready(api_key, jid)
            urls = find_video_urls(data)
            if not urls:
                # Print JSON for debugging if nothing found
                print(f"[WARN] No downloadable video URLs found for {jid}. Raw job JSON:")
                print(json.dumps(data, indent=2))
                continue

            for i, url in enumerate(urls):
                fname = guess_filename(jid, url, i)
                out_path = out_dir / fname
                if out_path.exists():
                    print(f"[{jid}] already exists: {out_path.name}")
                    continue
                print(f"[{jid}] downloading {url} -> {out_path.name}")
                download_with_resume(url, out_path)

        except Exception as e:
            print(f"[ERROR] {jid}: {e}", file=sys.stderr)

    print("Done.")

if __name__ == "__main__":
    main()
