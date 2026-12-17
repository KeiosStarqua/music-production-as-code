#!/usr/bin/env python3
"""Smoke test for ace_generate.py against a local fake ACE API."""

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

SCRIPT = Path(__file__).with_name("ace_generate.py")
spec = importlib.util.spec_from_file_location("ace_generate", SCRIPT)
ace = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ace)


class FakeAce(BaseHTTPRequestHandler):
    submitted = None
    polls = 0

    def log_message(self, *args):
        pass

    def send_json(self, code, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json" if raw is None else "audio/mpeg")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeAce.submitted = (self.path, self.headers.get("Authorization"), self.headers.get("Idempotency-Key"), body)
        self.send_json(202, {"task_id": "t_test", "status": "queued"})

    def do_GET(self):
        if self.path == "/v1/tasks/t_test":
            FakeAce.polls += 1
            if FakeAce.polls == 1:
                self.send_json(200, {"task_id": "t_test", "status": "queued"})
            else:
                url = f"http://127.0.0.1:{self.server.server_port}/dl/x"
                self.send_json(200, {"task_id": "t_test", "status": "succeeded", "result": {
                    "songs": [{"audio_url": url, "duration_sec": 12.5}], "warnings": []}})
        elif self.path == "/dl/x":
            self.send_json(200, None, raw=b"FAKEAUDIO")
        else:
            self.send_json(404, {"error": {"message": "not found", "retryable": False}})


class AceGenerateTest(unittest.TestCase):
    def test_submit_poll_download(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), FakeAce)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        FakeAce.polls = 0
        FakeAce.submitted = None
        try:
            with tempfile.TemporaryDirectory() as tmp:
                (Path(tmp) / ".env").write_text(
                    "ACE_API_KEY=from-dotenv\nACE_IDEMPOTENCY_KEY=from-dotenv\n# comment\n",
                    encoding="utf-8",
                )
                out = Path(tmp) / "song.mp3"
                env = {"ACE_IDEMPOTENCY_KEY": "from-env", "ACE_TASK_ID": ""}
                argv = ["ace_generate.py", "--style", "dreamy synthwave, airy female vocal",
                        "--lyrics", "[Verse]\nHello\n[Chorus]\nAgain", "--out", str(out)]
                old_cwd = os.getcwd()
                os.chdir(tmp)
                try:
                    with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(sys, "argv", argv), \
                            mock.patch.object(ace, "BASE", f"http://127.0.0.1:{server.server_port}"), \
                            mock.patch.object(ace.time, "sleep", lambda _: None):
                        self.assertEqual(ace.main(), 0)
                finally:
                    os.chdir(old_cwd)
                self.assertEqual(out.read_bytes(), b"FAKEAUDIO")
                path, auth, key, body = FakeAce.submitted
                self.assertEqual(path, "/v1/tasks")
                self.assertEqual(auth, "Bearer from-dotenv")
                self.assertEqual(key, "from-env")
                self.assertEqual(body, {
                    "capability": "song_generate",
                    "params": {
                        "model": "acemusic1.0",
                        "caption": "dreamy synthwave, airy female vocal",
                        "lyrics": "[Verse]\nHello\n[Chorus]\nAgain",
                        "formats": ["mp3"],
                    },
                })
                self.assertEqual(FakeAce.polls, 2)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
