#!/usr/bin/env python3
"""Smoke test for ace_transcribe.py against a local fake ACE API."""

import importlib.util
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).with_name("ace_transcribe.py")
spec = importlib.util.spec_from_file_location("ace_transcribe", SCRIPT)
ace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ace)


class FakeAce(BaseHTTPRequestHandler):
    upload_called = False
    submitted = None
    polls = 0

    def log_message(self, *args):
        pass

    def send_json(self, code, payload, raw=None, ctype="application/json"):
        data = raw if raw is not None else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/v1/uploads":
            self.rfile.read(int(self.headers["Content-Length"]))
            FakeAce.upload_called = True
            self.send_json(201, {"upload_id": "u_test", "url": f"{base}/v1/uploads/u_test",
                                 "format": "mp3", "duration_sec": 1, "expires_at": 9999999999})
        elif self.path == "/v1/tasks":
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            FakeAce.submitted = (self.headers.get("Authorization"), self.headers.get("Idempotency-Key"), body)
            self.send_json(202, {"task_id": "t_test", "status": "queued"})
        else:
            self.send_json(404, {"error": {"message": "not found", "retryable": False}})

    def do_GET(self):
        base = f"http://127.0.0.1:{self.server.server_port}"
        if self.path == "/v1/tasks/t_test":
            FakeAce.polls += 1
            if FakeAce.polls == 1:
                self.send_json(200, {"task_id": "t_test", "status": "running"})
            else:
                self.send_json(200, {"task_id": "t_test", "status": "succeeded", "result": {
                    "bpm": 92,
                    "chords": [{"start": 0, "end": 2, "chord": "C:maj"}],
                    "keys": [{"start": 0, "end": 10, "key": "C:major"}],
                    "structures": [{"start": 0, "end": 10, "structure": "verse"}],
                    "abc": "X:1\nT:Test\n",
                    "abc_melody": "X:1\nT:Melody\n",
                    "melody_mid_url": f"{base}/dl/melody.mid",
                    "full_mid_url": f"{base}/dl/full.mid",
                    "warnings": [],
                }})
        elif self.path == "/dl/melody.mid":
            self.send_json(200, None, raw=b"MELODY", ctype="audio/midi")
        elif self.path == "/dl/full.mid":
            self.send_json(200, None, raw=b"FULL", ctype="audio/midi")
        else:
            self.send_json(404, {"error": {"message": "not found", "retryable": False}})


class AceTranscribeTest(unittest.TestCase):
    def test_upload_submit_poll_download(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAce)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        FakeAce.upload_called = False
        FakeAce.submitted = None
        FakeAce.polls = 0
        try:
            with tempfile.TemporaryDirectory() as tmp:
                audio = Path(tmp) / "beat.mp3"
                audio.write_bytes(b"FAKEAUDIO")
                out_dir = Path(tmp) / "out"
                argv = ["ace_transcribe.py", str(audio), "--out-dir", str(out_dir)]
                env = {"ACE_API_KEY": "test-key", "ACE_API_BASE_URL": f"http://127.0.0.1:{server.server_port}"}
                with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "argv", argv), \
                        mock.patch.object(ace, "load_dotenv"), \
                        mock.patch.object(ace.time, "sleep", lambda _: None):
                    self.assertEqual(ace.main(), 0)
                self.assertTrue(FakeAce.upload_called)
                auth, key, body = FakeAce.submitted
                self.assertEqual(auth, "Bearer test-key")
                self.assertTrue(key)
                self.assertEqual(body, {
                    "capability": "score_transcribe",
                    "params": {"audio_url": f"http://127.0.0.1:{server.server_port}/v1/uploads/u_test"},
                })
                self.assertEqual((out_dir / "score.abc").read_text(), "X:1\nT:Test\n")
                self.assertEqual((out_dir / "melody.abc").read_text(), "X:1\nT:Melody\n")
                self.assertEqual((out_dir / "melody.mid").read_bytes(), b"MELODY")
                self.assertEqual((out_dir / "full.mid").read_bytes(), b"FULL")
                result = json.loads((out_dir / "result.json").read_text())
                self.assertEqual(result["bpm"], 92)
                self.assertEqual(FakeAce.polls, 2)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
