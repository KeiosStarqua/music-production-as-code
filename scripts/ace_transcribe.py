#!/usr/bin/env python3
"""Transcribe an audio file with the ACE Music API and save its score and MIDI.

Requires Python 3.10+ and requests (`pip install requests`).
Reads ACE_API_KEY (and optional ACE_API_BASE_URL, ACE_IDEMPOTENCY_KEY,
ACE_AUDIO_URL, ACE_TASK_ID) from the environment or `.env` in the current folder.

Usage:
  python scripts/ace_transcribe.py \
    "reference/[FREE] Indie x Bedroom Pop Type Beat - ＂say you will＂.mp3" \
    --out-dir scores/say-you-will

Outputs in --out-dir: result.json, score.abc, melody.abc, melody.mid, full.mid
(the ABC/MIDI files only when returned by the API).
"""

import argparse
import json
import math
import os
import sys
import time
import uuid
from pathlib import Path

import requests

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


def get_base() -> str:
    return os.environ.get("ACE_API_BASE_URL", "https://api.acemusic.ai").rstrip("/")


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


def upload_audio(path: Path, api_key: str) -> dict:
    if not path.is_file():
        raise RuntimeError(f"Audio file not found: {path}")
    if path.stat().st_size > 64 * 1024 * 1024:
        raise RuntimeError("Audio file is larger than the 64 MB upload limit.")
    with path.open("rb") as f:
        response = requests.post(
            f"{get_base()}/v1/uploads",
            headers=api_headers(api_key),
            files={"file": (path.name, f)},
            timeout=300,
        )
    if response.status_code == 201:
        return response.json()
    err = error_from(response)
    raise RuntimeError(f"Upload failed (HTTP {response.status_code}): {err.get('message')}")


def submit_task(body: dict, api_key: str, idempotency_key: str, deadline: float) -> dict:
    headers = {**api_headers(api_key), "Idempotency-Key": idempotency_key}
    retry_wait = 5
    while True:
        delay = retry_wait
        try:
            response = requests.post(f"{get_base()}/v1/tasks", headers=headers, json=body, timeout=120)
        except requests.RequestException as exc:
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
                "Submission outcome unresolved. Retry with the same ACE_IDEMPOTENCY_KEY, ACE_AUDIO_URL "
                "and inputs within 24 hours; do not switch keys."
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
                f"{get_base()}/v1/tasks/{task_id}",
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


def download_file(url: str, out: Path) -> None:
    response = requests.get(url, timeout=300)
    response.raise_for_status()
    tmp = out.with_name(out.name + ".part")
    tmp.write_bytes(response.content)
    tmp.replace(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe audio to a score with the ACE Music API.")
    parser.add_argument("audio", nargs="?", help="Audio file to upload and transcribe")
    parser.add_argument("--out-dir", default="scores", help="Directory for score/MIDI outputs (default: scores)")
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
        audio_url = os.environ.get("ACE_AUDIO_URL")
        if not audio_url:
            if not args.audio:
                print("Error: provide an audio file (or ACE_AUDIO_URL / ACE_TASK_ID).", file=sys.stderr)
                return 2
            upload = upload_audio(Path(args.audio), api_key)
            audio_url = upload["url"]
            if upload.get("upload_id"):
                print(f"Upload: {upload['upload_id']}", flush=True)
        print(f"Audio URL: {audio_url}", flush=True)
        print(f"Idempotency-Key: {idempotency_key}", flush=True)
        body = {"capability": "score_transcribe", "params": {"audio_url": audio_url}}
        task = submit_task(body, api_key, idempotency_key, deadline)
        task_id = task["task_id"]
        print(f"Task: {task_id}", flush=True)

    task = poll_task(task_id, api_key, deadline, first_wait=0 if resume_id else 5)
    result = task["result"]
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "result.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    saved = ["result.json"]
    if result.get("abc"):
        (out_dir / "score.abc").write_text(result["abc"], encoding="utf-8")
        saved.append("score.abc")
    if result.get("abc_melody"):
        (out_dir / "melody.abc").write_text(result["abc_melody"], encoding="utf-8")
        saved.append("melody.abc")
    for key, name in (("melody_mid_url", "melody.mid"), ("full_mid_url", "full.mid")):
        url = result.get(key)
        if url:
            download_file(url, out_dir / name)
            saved.append(name)

    for warning in result.get("warnings") or []:
        print(f"Warning: {warning}", file=sys.stderr)
    print(f"BPM: {result.get('bpm')}")
    keys = result.get("keys") or []
    if keys:
        print("Keys: " + ", ".join(f"{k.get('key')} ({k.get('start')}–{k.get('end')}s)" for k in keys))
    structures = result.get("structures") or []
    if structures:
        print("Sections: " + ", ".join(f"{s.get('structure')} ({s.get('start')}–{s.get('end')}s)" for s in structures))
    print(f"Chords: {len(result.get('chords') or [])}")
    print(f"Saved in {out_dir}: " + ", ".join(saved))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, TimeoutError, requests.RequestException) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
