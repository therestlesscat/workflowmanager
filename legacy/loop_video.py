#!/usr/bin/env python3
"""
sora2_loop_existing_video.py — Sora 2 / 2-Pro: ask the API to make a seamless loop from an existing video.

• No ffmpeg fallback. This relies on Sora's video-to-video (edit/inpaint) capability.
• Reads API key from OPENAI_API_KEY.txt in the same folder.
• Usage:
    python sora2_loop_existing_video.py --input "D:\\clips\\scene.mp4" --seconds 8 --model sora-2
    python sora2_loop_existing_video.py --input "D:\\clips\\scene.mp4" --seconds 12 --model sora-2-pro --no-size
"""

import argparse, mimetypes, sys, time, json
from pathlib import Path
import requests

API_BASE = "https://api.openai.com/v1"
ALLOWED_SECONDS = (4, 8, 12)
ENTITLEMENT_STRINGS = [
    "Video inpaint is not available for your organization",
    "video edit is not available",
    "input_reference is not supported for your organization",
]

def read_api_key() -> str:
    p = Path(__file__).resolve().parent / "OPENAI_API_KEY.txt"
    if not p.exists():
        sys.exit("[error] OPENAI_API_KEY.txt not found next to script.")
    key = p.read_text(encoding="utf-8").strip()
    if not key.startswith("sk-"):
        sys.exit("[error] Invalid API key in OPENAI_API_KEY.txt.")
    return key

def H(key): return {"Authorization": f"Bearer {key}"}

def nearest_allowed_seconds(x: float) -> int:
    return min(ALLOWED_SECONDS, key=lambda v: abs(v - x))

def create_job_openai(api_key: str, model: str, video: Path, seconds: float, send_size: bool, width: int, height: int) -> str:
    """Create a Sora 2/2-Pro job to loop an existing video. Requires video edit/inpaint entitlement."""

    url = f"{API_BASE}/videos"
    prompt = (
        "Create a seamless looping version of the provided video. "
        "Ensure the last frame matches the first without visible jump; no camera drift or parallax."
    )

    mime = mimetypes.guess_type(str(video))[0] or "video/mp4"
    sec = nearest_allowed_seconds(seconds)  # clamp to 4/8/12

    # Try common payloads in order:
    payloads = []
    base = {"model": model, "prompt": prompt}
    if send_size:
        size_str = f"{width}x{height}"
        payloads.append({**base, "seconds": str(sec), "size": size_str})
        payloads.append({**base, "n_seconds": str(sec), "size": size_str})
    payloads.append({**base, "seconds": str(sec)})
    payloads.append({**base, "n_seconds": str(sec)})

    last_err = None
    for data in payloads:
        files = {"input_reference": (video.name, open(video, "rb"), mime)}
        print(f"[create] POST {url}  model={model} fields={list(data.keys())}, upload_key=input_reference")
        r = requests.post(url, headers=H(api_key), files=files, data=data, timeout=180)
        try:
            files["input_reference"][1].close()
        except Exception:
            pass

        if r.ok:
            js = r.json()
            vid = js.get("id") or js.get("video", {}).get("id")
            if vid:
                print(f"[create] video_id={vid} status={js.get('status')}")
                return vid
            last_err = f"Unexpected response (no id): {js}"
            print(f"[warn] {last_err}")
        else:
            text = r.text
            print(f"[warn] {r.status_code}: {text[:400]}")
            # If this is clearly an entitlement issue, stop immediately with a clear message
            if any(s.lower() in text.lower() for s in ENTITLEMENT_STRINGS):
                sys.exit(
                    "[error] Your organization doesn't have Sora video edit/inpaint enabled for API.\n"
                    "        Ask your OpenAI admin/support to enable video-to-video editing for Sora 2 / Sora 2 Pro.\n"
                    "        (Web app access may differ from API entitlements.)"
                )
            last_err = text

    sys.exit(f"[create] All payload variants were rejected by the server.\nLast error:\n{last_err}")

def poll(api_key: str, vid: str, every=5):
    url = f"{API_BASE}/videos/{vid}"
    while True:
        r = requests.get(url, headers=H(api_key), timeout=60)
        if not r.ok:
            sys.exit(f"[poll] {r.status_code}: {r.text[:400]}")
        js = r.json()
        st = (js.get("status") or "unknown").lower()
        print(f"[poll] {vid} → {st}")
        if st in ("succeeded", "completed", "ready"):
            return js
        if st in ("failed", "error", "cancelled"):
            print("[poll] Final JSON:", json.dumps(js, indent=2))
            sys.exit(1)
        time.sleep(every)

def download_content(api_key: str, vid: str, out_path: Path) -> bool:
    url = f"{API_BASE}/videos/{vid}/content"
    print(f"[download] GET {url}")
    with requests.get(url, headers=H(api_key), stream=True, timeout=600) as r:
        if not r.ok:
            print(f"[download] /content failed: {r.status_code}: {r.text[:400]}")
            return False
        tmp = out_path.with_suffix(out_path.suffix + ".part")
        with open(tmp, "wb") as f:
            for chunk in r.iter_content(256 * 1024):
                if chunk: f.write(chunk)
        tmp.rename(out_path)
    print(f"[done] Saved {out_path}")
    return True

def download_from_assets(status_json: dict, out_path: Path) -> bool:
    try:
        assets = status_json.get("assets") or status_json.get("result", {}).get("assets") or []
        url = None
        for a in assets:
            url = a.get("url") or a.get("href")
            if url: break
        if not url:
            print("[download] No asset URL found in job JSON.")
            return False
        print(f"[download] Fetching asset: {url}")
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            tmp = out_path.with_suffix(out_path.suffix + ".part")
            with open(tmp, "wb") as f:
                for chunk in r.iter_content(256 * 1024):
                    if chunk: f.write(chunk)
            tmp.rename(out_path)
        print(f"[done] Saved {out_path}")
        return True
    except Exception as e:
        print(f"[download] Asset fallback failed: {e}")
        return False

def main():
    ap = argparse.ArgumentParser(description="Loop an existing video using Sora 2 / Sora 2 Pro (API). Requires video edit/inpaint entitlement.")
    ap.add_argument("--input", "-i", required=True, help="Path to input video.")
    ap.add_argument("--seconds", type=float, default=8, help="Desired loop length; will clamp to 4/8/12.")
    ap.add_argument("--model", default="sora-2", choices=["sora-2", "sora-2-pro"], help="Sora model to use.")
    ap.add_argument("--width", type=int, default=1080, help="Used only if size is sent.")
    ap.add_argument("--height", type=int, default=1920, help="Used only if size is sent.")
    ap.add_argument("--no-size", action="store_true", help="Do not send size; let server default.")
    args = ap.parse_args()

    in_path = Path(args.input).expanduser().resolve()
    if not in_path.exists():
        sys.exit(f"[error] File not found: {in_path}")

    out_path = in_path.with_name(in_path.stem + f"_loop_{args.model}.mp4")
    api_key = read_api_key()

    print(f"[info] Input:  {in_path}")
    print(f"[info] Model:  {args.model}")
    print(f"[info] seconds={args.seconds} (clamped to {ALLOWED_SECONDS})  size={'omitted' if args.no_size else f'{args.width}x{args.height}'}")

    vid = create_job_openai(api_key, args.model, in_path, args.seconds, not args.no_size, args.width, args.height)
    status = poll(api_key, vid)

    if not download_content(api_key, vid, out_path):
        if not download_from_assets(status, out_path):
            print("[error] Could not download via /content or assets JSON. See status JSON above.")
            sys.exit(1)

    print(f"[success] Saved: {out_path}")

if __name__ == "__main__":
    main()
