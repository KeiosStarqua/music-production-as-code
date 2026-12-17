#!/usr/bin/env python3
"""Generate a song with the ACE Music API, wait for it, and save the audio.

Requires Python 3.10+ and requests (`pip install requests`).

If ACE_API_KEY is not exported, it is also read from a `.env` file in the current folder
(already-set environment variables take precedence).

Usage:
  export ACE_API_KEY=...
  python scripts/ace_generate.py \
    --style "Lo-fi hip hop, mellow male vocal, dusty drums, warm Rhodes" \
    --lyrics $'[Verse]\nCoffee on the window sill\n[Chorus]\nTake it slow, take it slow' \
    --out song.mp3

If generation is interrupted or times out, keep the printed task id and rerun with
ACE_TASK_ID=<task_id> to poll the same task without submitting (or paying) again.
If a submission response is lost, keep the printed Idempotency-Key and rerun with
ACE_IDEMPOTENCY_KEY=<key> and the same inputs to retry safely within 24 hours.
"""

import argparse
import math
import os
import sys
import time
import uuid
from pathlib import Path

import requests

BASE = os.environ.get("ACE_API_BASE_URL", "https://api.acemusic.ai").rstrip("/")
MODEL = "acemusic1.0"
WAIT_LIMIT_SEC = 900  # sample-script limit, not an API task limit


def load_dotenv(path: Path) -> None:
    if not path.is_file():
        return
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        if "=" not in line:
            continue
        key, value = (part.strip() for part in line.split("=", 1))
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def api_headers(api_key: str) -> dict:
    return {"Authorization": f"Bearer {api_key}"}


def error_from(response: requests.Response) -> dict:
    try:
        payload = response.json()
        err = payload.get("error") if isinstance(payload, dict) else None
    except ValueError:
        err = None
    if not isinstance(err, dict):
        err = {"message": response.text[:300], "retryable": response.status_code >= 500}
    return err


def retry_delay(err: dict, fallback: float) -> float:
    after = err.get("retry_after_sec")
    if isinstance(after, (int, float)) and not isinstance(after, bool) and math.isfinite(after) and after >= 0:
        return float(after)
    return fallback


def submit_task(body: dict, api_key: str, idempotency_key: str, deadline: float) -> dict:
    headers = {**api_headers(api_key), "Idempotency-Key": idempotency_key}
    retry_wait = 5
    while True:
        delay = retry_wait
        try:
            response = requests.post(f"{BASE}/v1/tasks", headers=headers, json=body, timeout=120)
        except requests.RequestException as exc:
            # Outcome unknown: retry with the same key and body.
            err = {"message": str(exc), "retryable": True}
        else:
            if response.status_code == 202:
                return response.json()
            err = error_from(response)
            if err.get("retryable") is not True:
                raise RuntimeError(f"Submission failed (HTTP {response.status_code}): {err.get('message')}")
            delay = retry_delay(err, retry_wait)

        if time.monotonic() + delay >= deadline:
            raise TimeoutError(
                "Submission outcome unresolved. Retry with the same ACE_IDEMPOTENCY_KEY and inputs "
                "within 24 hours; do not switch keys."
            )
        time.sleep(delay)
        retry_wait = min(retry_wait * 2, 60)


def poll_task(task_id: str, api_key: str, deadline: float, first_wait: float = 5) -> dict:
    task = {"task_id": task_id, "status": "queued"}
    wait = first_wait
    retry_wait = 5
    while task["status"] not in ("succeeded", "failed"):
        remaining = deadline - time.monotonic()
        if remaining <= wait:
            raise TimeoutError(
                f"Wait limit reached; rerun with ACE_TASK_ID={task_id}. Do not resubmit."
            )
        time.sleep(wait)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Wait limit reached; rerun with ACE_TASK_ID={task_id}. Do not resubmit."
            )
        try:
            response = requests.get(
                f"{BASE}/v1/tasks/{task_id}",
                headers=api_headers(api_key),
                timeout=min(30, remaining),
            )
        except requests.RequestException:
            wait = retry_wait
            retry_wait = min(retry_wait * 2, 60)
            continue

        if response.status_code == 429 or response.status_code >= 500:
            err = error_from(response)
            if err.get("retryable") is False:
                raise RuntimeError(f"Task query failed (HTTP {response.status_code}): {err.get('message')}")
            wait = retry_delay(err, retry_wait)
            retry_wait = min(retry_wait * 2, 60)
            continue
        if response.status_code != 200:
            err = error_from(response)
            raise RuntimeError(f"Task query failed (HTTP {response.status_code}): {err.get('message')}")

        task = response.json()
        wait = 5
        retry_wait = 5

    if task["status"] != "succeeded":
        err = task.get("error") or {}
        hint = (
            "Fix the input before resubmitting."
            if err.get("retryable") is False
            else "This failure is retryable; submit it again as a new task."
        )
        raise RuntimeError(f"Task {task_id} failed: {err.get('message', 'unknown error')} ({hint})")
    return task


def download_audio(url: str, out: Path) -> None:
    response = requests.get(url, timeout=300)
    response.raise_for_status()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    tmp.write_bytes(response.content)
    tmp.replace(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a song with the ACE Music API.")
    parser.add_argument("--style", help="Style description/caption (English works best, up to 2000 chars)")
    parser.add_argument("--lyrics", default="", help="Lyrics with [Verse]/[Chorus] tags; omit for instrumental")
    parser.add_argument("--out", default="song.mp3", help="Output audio path (default: song.mp3)")
    args = parser.parse_args()

    load_dotenv(Path.cwd() / ".env")
    api_key = os.environ.get("ACE_API_KEY")
    if not api_key:
        print("Error: set ACE_API_KEY first.", file=sys.stderr)
        return 1

    resume_id = os.environ.get("ACE_TASK_ID")
    idempotency_key = os.environ.get("ACE_IDEMPOTENCY_KEY") or str(uuid.uuid4())
    deadline = time.monotonic() + WAIT_LIMIT_SEC

    if resume_id:
        task_id = resume_id
    else:
        if not args.style:
            print("Error: --style is required when submitting a new task.", file=sys.stderr)
            return 2
        print(f"Idempotency-Key: {idempotency_key}", flush=True)
        params = {
            "model": MODEL,
            "caption": args.style,
            "formats": ["mp3"],
        }
        if args.lyrics:
            params["lyrics"] = args.lyrics
        body = {"capability": "song_generate", "params": params}
        task = submit_task(body, api_key, idempotency_key, deadline)
        task_id = task["task_id"]
        print(f"Task: {task_id}", flush=True)

    task = poll_task(task_id, api_key, deadline, first_wait=0 if resume_id else 5)
    result = task["result"]
    for warning in result.get("warnings") or []:
        print(f"Warning: {warning}", file=sys.stderr)

    song = result["songs"][0]
    url = song.get("audio_url")
    if not url:
        raise RuntimeError(f"Task {task_id} succeeded but returned no audio_url; see task result.")
    out = Path(args.out)
    download_audio(url, out)
    duration = song.get("duration_sec")
    print(f"Saved {out}" + (f" ({duration:.1f}s)" if isinstance(duration, (int, float)) else ""))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, TimeoutError, requests.RequestException) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
