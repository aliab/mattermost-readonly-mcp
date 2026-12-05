"""Tests run against a fake Mattermost server on localhost; no real account is used."""
import json
import os
import subprocess
import sys
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ME, OTHER, CHANNEL, DM = "m" * 26, "o" * 26, "c" * 26, "d" * 26
POSTS = {"order": ["p2", "p1"], "posts": {
    "p1": {"id": "p1", "user_id": OTHER, "create_at": 1000000000000,
           "message": "hello", "root_id": ""},
    "p2": {"id": "p2", "user_id": ME, "create_at": 1000000060000,
           "message": "reply", "root_id": "p1"},
}}
ROUTES = {
    "/users/me": {"id": ME, "username": "alice"},
    "/users/me/teams": [{"id": "t1", "name": "myteam"}],
    "/users/me/teams/t1/channels": [
        {"id": CHANNEL, "type": "O", "name": "dev", "display_name": "Dev"},
        {"id": DM, "type": "D", "name": ME + "__" + OTHER, "display_name": ""},
    ],
    "/users/ids": [{"id": ME, "username": "alice"}, {"id": OTHER, "username": "bob"}],
    "/teams/name/myteam/channels/name/dev": {"id": CHANNEL},
    f"/channels/{CHANNEL}/posts": POSTS,
    f"/channels/{DM}/posts": POSTS,
    "/posts/p1/thread": POSTS,
    "/teams/t1/posts/search": POSTS,
}


class FakeMattermost(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        path = self.path.split("?")[0].replace("/api/v4", "", 1)
        if path == "/redirect":
            status = 302
        elif self.headers.get("Authorization") != "Bearer test-token":
            status = 401
        else:
            status = 200 if path in ROUTES else 404
        self.send_response(status)
        if status == 302:
            self.send_header("Location", "/api/v4/users/me")
        self.end_headers()
        self.wfile.write(json.dumps(ROUTES.get(path, {})).encode())

    do_GET = do_POST = respond


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeMattermost)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.env = dict(os.environ, MM_URL=f"http://127.0.0.1:{cls.server.server_port}",
                       MM_TOKEN="test-token", NO_PROXY="127.0.0.1")

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def run_script(self, script, *args, stdin=None, **env):
        return subprocess.run(
            [sys.executable, "-B", os.path.join(ROOT, script), *args],
            input=stdin, env=dict(self.env, **env),
            capture_output=True, text=True, timeout=30)


class CliTest(Base):
    def test_whoami(self):
        self.assertEqual(self.run_script("mm.py", "whoami").stdout.strip(), "alice")

    def test_channels_label_direct_messages(self):
        out = self.run_script("mm.py", "channels").stdout
        self.assertIn("@bob", out)
        self.assertIn("dev", out)

    def test_read_by_name_team_and_user(self):
        for target in ("dev", "myteam/dev", "@bob"):
            out = self.run_script("mm.py", "read", target).stdout
            self.assertLess(out.index("hello"), out.index("reply"), target)

    def test_thread_and_search(self):
        self.assertIn("hello", self.run_script("mm.py", "thread", "p1").stdout)
        self.assertIn("hello", self.run_script("mm.py", "search", "hello").stdout)

    def test_bad_token(self):
        result = self.run_script("mm.py", "whoami", MM_TOKEN="wrong")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("401", result.stderr)

    def test_plain_http_to_remote_host_is_refused(self):
        result = self.run_script("mm.py", "whoami", MM_URL="http://chat.example.com")
        self.assertIn("https://", result.stderr)

    def test_redirect_is_not_followed(self):
        result = self.run_script("mm.py", "thread", "../redirect")
        self.assertNotEqual(result.returncode, 0)


class McpTest(Base):
    def exchange(self, *requests):
        lines = "".join(json.dumps(dict(r, jsonrpc="2.0")) + "\n" for r in requests)
        result = self.run_script("mm_mcp.py", stdin=lines)
        self.assertEqual(result.returncode, 0, result.stderr)
        return [json.loads(line) for line in result.stdout.splitlines()]

    def call(self, name, arguments):
        return self.exchange({"id": 1, "method": "tools/call",
                              "params": {"name": name, "arguments": arguments}})[0]["result"]

    def test_initialize_and_list(self):
        replies = self.exchange(
            {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
            {"method": "notifications/initialized"},
            {"id": 2, "method": "tools/list"})
        self.assertEqual(len(replies), 2)
        self.assertEqual(len(replies[1]["result"]["tools"]), 5)

    def test_read_channel(self):
        result = self.call("read_channel", {"channel": "myteam/dev", "limit": 2})
        self.assertFalse(result["isError"])
        self.assertIn("hello", result["content"][0]["text"])

    def test_missing_argument_is_an_error(self):
        self.assertTrue(self.call("read_channel", {})["isError"])

    def test_unknown_method(self):
        self.assertEqual(self.exchange({"id": 1, "method": "nope"})[0]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
