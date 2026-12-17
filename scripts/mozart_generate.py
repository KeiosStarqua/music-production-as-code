#!/usr/bin/env python3
"""Generate a song with the Mozart REST API, wait for it, and save both songs.

Requires Python 3.10+ and requests (`pip install requests`).

MOZART_API_KEY is read from the environment; if unset, it is also read from a `.env`
file in the current folder (already-set environment variables take precedence).

Usage:
  python scripts/mozart_generate.py --prompt "Upbeat synth-pop about a summer road trip" --dry-run
  python scripts/mozart_generate.py --prompt "Upbeat synth-pop about a summer road trip" --out-dir mozart

A song request costs 25 credits and makes two songs. Always run with --dry-run first to
check the price. Each write sends a fresh `idempotency-key` header.

If generation is interrupted or times out, keep the printed job id and rerun with
MOZART_JOB_ID=<job_id> to poll the same job without submitting (or paying) again.
If a submission response is lost, keep the printed Idempotency-Key and rerun with
MOZART_IDEMPOTENCY_KEY=<key> and the same inputs to retry safely within 24 hours.
"""

import argparse
import os
import sys
import time
import uuid
from pathlib import Path

import requests

BASE = os.environ.get("MOZART_API_BASE_URL", "https://api.mozartai.com/v1").rstrip("/")
WAIT_LIMIT_SEC = 900  # sample-script limit, not an API job limit
POLL_WAIT_SECONDS = 25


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
        err = {"message": response.text[:300]}
    return err


def describe_error(err: dict) -> str:
    code = err.get("code")
    message = err.get("message") or "unknown error"
    text = f"{code}: {message}" if code else message
    if err.get("next_step"):
        text += f" ({err['next_step']})"
    return text


def retry_delay(response: requests.Response | None, err: dict, fallback: float) -> float:
    values = []
    if response is not None:
        values.append(response.headers.get("Retry-After"))
    values.append(err.get("retry_after_seconds"))
    for value in values:
        try:
            seconds = float(value)
        except (TypeError, ValueError):
            continue
        if seconds >= 0:
            return seconds
    return fallback


def is_retryable(status: int | None, err: dict) -> bool:
    if status is None:
        return True
    return status in (429, 500, 503) or err.get("type") in (
        "rate_limited",
        "limit_reached",
        "internal",
        "provider_unavailable",
        "service_unavailable",
    )


def submit_song(body: dict, api_key: str, idempotency_key: str, deadline: float) -> dict:
    headers = {**api_headers(api_key), "idempotency-key": idempotency_key}
    retry_wait = 5
    while True:
        try:
            response = requests.post(f"{BASE}/songs", headers=headers, json=body, timeout=120)
        except requests.RequestException as exc:
            response, status, err = None, None, {"message": str(exc)}
        else:
            if response.status_code == 202:
                return response.json()
            status, err = response.status_code, error_from(response)
            if not is_retryable(status, err):
                raise RuntimeError(f"Song request failed (HTTP {status}): {describe_error(err)}")

        delay = retry_delay(response, err, retry_wait)
        if time.monotonic() + delay >= deadline:
            raise TimeoutError(
                "Submission outcome unresolved. Retry with the same MOZART_IDEMPOTENCY_KEY and "
                "inputs within 24 hours; do not switch keys."
            )
        time.sleep(delay)
        retry_wait = min(retry_wait * 2, 60)


def wait_for_job(job_id: str, api_key: str, deadline: float) -> dict:
    retry_wait = 5
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError(
                f"Wait limit reached; rerun with MOZART_JOB_ID={job_id}. Do not resubmit."
            )
        wait_seconds = min(POLL_WAIT_SECONDS, max(1, int(remaining)))
        try:
            response = requests.post(
                f"{BASE}/jobs/wait",
                headers=api_headers(api_key),
                json={"job_ids": [job_id], "until": "complete", "wait_seconds": wait_seconds},
                timeout=wait_seconds + 30,
            )
        except requests.RequestException as exc:
            response, status, err = None, None, {"message": str(exc)}
        else:
            if response.status_code == 200:
                payload = response.json()
                jobs = payload.get("jobs") or []
                job = jobs[0] if jobs else None
                if job and job.get("status") in ("succeeded", "failed", "cancelled"):
                    if job["status"] != "succeeded":
                        raise RuntimeError(
                            f"Job {job_id} {job['status']}: {describe_error(job.get('error') or {})}"
                        )
                    return job
                if job and payload.get("all_settled"):
                    raise RuntimeError(f"Job {job_id} settled without succeeding.")
                retry_wait = 5
                continue
            status, err = response.status_code, error_from(response)
            if not is_retryable(status, err):
                raise RuntimeError(f"Job wait failed (HTTP {status}): {describe_error(err)}")

        delay = retry_delay(response, err, retry_wait)
        if time.monotonic() + delay >= deadline:
            raise TimeoutError(
                f"Wait limit reached; rerun with MOZART_JOB_ID={job_id}. Do not resubmit."
            )
        time.sleep(delay)
        retry_wait = min(retry_wait * 2, 60)


def download_song(song_id: str, fmt: str, api_key: str, out: Path) -> None:
    # A fresh idempotency key per write, even though the download route does not require one.
    headers = {**api_headers(api_key), "idempotency-key": str(uuid.uuid4())}
    response = requests.post(
        f"{BASE}/songs/{song_id}/download",
        headers=headers,
        json={"format": fmt},
        timeout=60,
    )
    if response.status_code != 200:
        raise RuntimeError(
            f"Download link failed (HTTP {response.status_code}): {describe_error(error_from(response))}"
        )
    url = response.json().get("url")
    if not url:
        raise RuntimeError(f"Download link for song {song_id} returned no url.")
    audio = requests.get(url, timeout=300)
    audio.raise_for_status()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".part")
    tmp.write_bytes(audio.content)
    tmp.replace(out)


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a song with the Mozart REST API.")
    parser.add_argument("--prompt", help="What the song should be (style, mood, instruments, subject)")
    parser.add_argument("--lyrics", default="", help="Words to sing with optional [Verse]/[Chorus] tags")
    parser.add_argument("--instrumental", action="store_true", help="Make the songs without vocals")
    parser.add_argument("--title", help="Title of every song the job makes")
    parser.add_argument("--duration-seconds", type=int, help="Requested song length in seconds (model permitting)")
    parser.add_argument("--dry-run", action="store_true", help="Print the cost and balance; spend nothing")
    parser.add_argument("--format", default="mp3", choices=["mp3", "wav", "flac", "m4a"])
    parser.add_argument("--out-dir", default="mozart", help="Folder for downloaded songs (default: mozart)")
    args = parser.parse_args()

    load_dotenv(Path.cwd() / ".env")
    api_key = os.environ.get("MOZART_API_KEY")
    if not api_key:
        print("Error: set MOZART_API_KEY first.", file=sys.stderr)
        return 1
    if args.instrumental and args.lyrics:
        print("Error: --instrumental and --lyrics cannot be used together.", file=sys.stderr)
        return 2

    resume_id = os.environ.get("MOZART_JOB_ID")
    idempotency_key = os.environ.get("MOZART_IDEMPOTENCY_KEY") or str(uuid.uuid4())
    deadline = time.monotonic() + WAIT_LIMIT_SEC

    if resume_id:
        job_id = resume_id
        print(f"Resuming job: {job_id}", flush=True)
    else:
        if not args.prompt:
            print("Error: --prompt is required when submitting a new song.", file=sys.stderr)
            return 2
        body = {"prompt": args.prompt}
        if args.lyrics:
            body["lyrics"] = args.lyrics
        if args.instrumental:
            body["instrumental"] = True
        if args.title:
            body["title"] = args.title
        if args.duration_seconds is not None:
            body["duration_seconds"] = args.duration_seconds
        if args.dry_run:
            body["dry_run"] = True

        print(f"Idempotency-Key: {idempotency_key}", flush=True)
        answer = submit_song(body, api_key, idempotency_key, deadline)
        if args.dry_run:
            estimate = answer.get("estimate") or {}
            print(f"Dry run: {estimate.get('credits_required')} credits required; "
                  f"balance {estimate.get('balance')} -> {estimate.get('balance_after')}. "
                  "No job started, no credits spent.")
            return 0
        job_id = (answer.get("job") or {}).get("id")
        if not job_id:
            raise RuntimeError("Song request returned no job id.")
        print(f"Job: {job_id}", flush=True)

    job = wait_for_job(job_id, api_key, deadline)
    song_ids = job.get("song_ids") or []
    print(f"Status: {job.get('status')}; credits charged: {job.get('credits_charged')}; "
          f"songs: {', '.join(song_ids) or 'none'}")
    out_dir = Path(args.out_dir)
    for index, song_id in enumerate(song_ids, start=1):
        out = out_dir / f"{job_id}-{index}.{args.format}"
        download_song(song_id, args.format, api_key, out)
        print(f"Saved {out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (RuntimeError, TimeoutError, requests.RequestException) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1)
