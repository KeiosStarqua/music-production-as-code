#!/usr/bin/env python3
"""Smoke test for mozart_generate.py against a local fake Mozart API."""

import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).with_name("mozart_generate.py")
spec = importlib.util.spec_from_file_location("mozart_generate", SCRIPT)
mozart = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mozart)


class FakeMozart(BaseHTTPRequestHandler):
    sends = []
    waits = []
    downloads = []
    polls = 0

    def log_message(self, *args):
        pass

    def send_json(self, code, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "audio/mpeg" if raw is not None else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/songs":
            FakeMozart.sends.append(
                (self.headers.get("Authorization"), self.headers.get("idempotency-key"), body)
            )
            if body.get("dry_run"):
                payload = {
                    "dry_run": True,
                    "estimate": {"credits_required": 25, "balance": 100, "balance_after": 75},
                    "job": None,
                    "balance_after": None,
                }
            else:
                payload = {
                    "dry_run": False,
                    "estimate": None,
                    "job": {
                        "id": "job_test",
                        "object": "job",
                        "kind": "song",
                        "status": "queued",
                        "playable": False,
                        "song_ids": ["song_1", "song_2"],
                        "outputs": [],
                        "credits_charged": None,
                        "credits_refunded": False,
                        "error": None,
                    },
                    "balance_after": None,
                }
            self.send_json(202, payload)
        elif self.path == "/v1/jobs/wait":
            FakeMozart.waits.append(
                (self.headers.get("Authorization"), self.headers.get("idempotency-key"), body)
            )
            FakeMozart.polls += 1
            if FakeMozart.polls == 1:
                job = {
                    "id": "job_test",
                    "object": "job",
                    "kind": "song",
                    "status": "queued",
                    "playable": False,
                    "song_ids": ["song_1", "song_2"],
                    "outputs": [],
                    "credits_charged": None,
                    "credits_refunded": False,
                    "error": None,
                }
                self.send_json(200, {"jobs": [job], "all_settled": False})
            else:
                job = {
                    "id": "job_test",
                    "object": "job",
                    "kind": "song",
                    "status": "succeeded",
                    "playable": True,
                    "song_ids": ["song_1", "song_2"],
                    "outputs": [],
                    "credits_charged": 25,
                    "credits_refunded": False,
                    "error": None,
                }
                self.send_json(200, {"jobs": [job], "all_settled": True})
        elif self.path.startswith("/v1/songs/") and self.path.endswith("/download"):
            song_id = self.path.split("/")[3]
            FakeMozart.downloads.append(
                (song_id, self.headers.get("Authorization"), self.headers.get("idempotency-key"), body)
            )
            self.send_json(200, {
                "song_id": song_id,
                "format": body.get("format"),
                "url": f"http://127.0.0.1:{self.server.server_port}/dl/{song_id}.mp3",
                "content_type": "audio/mpeg",
            })
        else:
            self.send_json(404, {"error": {"type": "not_found", "code": "NOT_FOUND", "message": "not found"}})

    def do_GET(self):
        if self.path in ("/dl/song_1.mp3", "/dl/song_2.mp3"):
            self.send_json(200, None, raw=("SONG1" if "song_1" in self.path else "SONG2").encode())
        else:
            self.send_json(404, {"error": {"message": "not found"}})


class MozartGenerateTest(unittest.TestCase):
    def setUp(self):
        FakeMozart.sends = []
        FakeMozart.waits = []
        FakeMozart.downloads = []
        FakeMozart.polls = 0
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeMozart)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_port}/v1"
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = Path(self.tmp.name)
        self.old_cwd = os.getcwd()
        os.chdir(self.cwd)

    def tearDown(self):
        os.chdir(self.old_cwd)
        self.tmp.cleanup()
        self.server.shutdown()
        self.server.server_close()

    def run_cli(self, argv, env):
        stdout, stderr = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "argv", argv), \
                mock.patch.object(mozart, "BASE", self.base), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = mozart.main()
        return code, stdout.getvalue(), stderr.getvalue()

    def test_dry_run_uses_dotenv_key_and_spends_nothing(self):
        (self.cwd / ".env").write_text("MOZART_API_KEY=from-dotenv\n", encoding="utf-8")
        code, out, err = self.run_cli(
            ["mozart_generate.py", "--prompt", "sunny synth pop", "--dry-run"], {}
        )
        self.assertEqual(code, 0, err)
        self.assertIn("25 credits required", out)
        self.assertEqual(len(FakeMozart.sends), 1)
        auth, key, body = FakeMozart.sends[0]
        self.assertEqual(auth, "Bearer from-dotenv")
        self.assertTrue(key)
        uuid.UUID(key)
        self.assertEqual(body, {"prompt": "sunny synth pop", "dry_run": True})
        self.assertEqual(FakeMozart.waits, [])
        self.assertEqual(FakeMozart.downloads, [])

    def test_real_run_waits_and_downloads_with_fresh_keys(self):
        code, out, err = self.run_cli(
            ["mozart_generate.py", "--prompt", "sunny synth pop", "--title", "Test Song",
             "--out-dir", str(self.cwd / "out")],
            {"MOZART_API_KEY": "from-env"},
        )
        self.assertEqual(code, 0, err)
        self.assertIn("Job: job_test", out)
        self.assertEqual(len(FakeMozart.sends), 1)
        auth, send_key, body = FakeMozart.sends[0]
        self.assertEqual(auth, "Bearer from-env")
        uuid.UUID(send_key)
        self.assertEqual(body, {"prompt": "sunny synth pop", "title": "Test Song"})
        self.assertEqual(len(FakeMozart.waits), 2)
        for wait_auth, wait_key, wait_body in FakeMozart.waits:
            self.assertEqual(wait_auth, "Bearer from-env")
            self.assertIsNone(wait_key)
            self.assertEqual(wait_body, {"job_ids": ["job_test"], "until": "complete", "wait_seconds": 25})
        self.assertEqual([d[0] for d in FakeMozart.downloads], ["song_1", "song_2"])
        download_keys = [d[2] for d in FakeMozart.downloads]
        for item in FakeMozart.downloads:
            self.assertEqual(item[1], "Bearer from-env")
            self.assertEqual(item[3], {"format": "mp3"})
            uuid.UUID(item[2])
        self.assertEqual(len(set(download_keys + [send_key])), 3)
        self.assertEqual((self.cwd / "out" / "job_test-1.mp3").read_bytes(), b"SONG1")
        self.assertEqual((self.cwd / "out" / "job_test-2.mp3").read_bytes(), b"SONG2")


if __name__ == "__main__":
    unittest.main()
