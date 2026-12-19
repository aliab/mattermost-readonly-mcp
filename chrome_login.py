#!/usr/bin/env python3
"""Open Chrome on your Mattermost, wait for you to log in, print the session token.

Used by login.sh. Opens a dedicated Chrome profile (so your normal browser is
untouched), polls its cookies over the local DevTools port until a working
MMAUTHTOKEN appears, then closes the window. The token goes to stdout; progress
messages go to stderr. Standard library only.
"""
import base64
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.parse

TIMEOUT = 300  # seconds to wait for the login
PROFILE = os.path.expanduser("~/Library/Application Support/mattermost-readonly-mcp/chrome-profile")
BROWSERS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
]


def log(message):
    print(message, file=sys.stderr, flush=True)


class WebSocket:
    """Just enough of RFC 6455 to talk to the Chrome DevTools protocol."""

    def __init__(self, host, port, path):
        self.sock = socket.create_connection((host, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            (
                f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n"
            ).encode()
        )
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1)
            if not chunk:
                raise OSError("DevTools closed the connection")
            head += chunk
        if b" 101 " not in head.split(b"\r\n")[0]:
            raise OSError("DevTools refused the WebSocket: " + head.split(b"\r\n")[0].decode())

    def send(self, text):
        data = text.encode()
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            header += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        header += mask
        self.sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise OSError("DevTools closed the connection")
            buf += chunk
        return buf

    def recv(self):
        message = b""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            payload = self._read(n)
            opcode = b1 & 0x0F
            if opcode == 8:
                raise OSError("DevTools closed the connection")
            if opcode in (1, 2, 0):
                message += payload
                if b1 & 0x80:
                    return message.decode()

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


class Devtools:
    def __init__(self, ws):
        self.ws = ws
        self.next_id = 0

    def call(self, method, **params):
        self.next_id += 1
        want = self.next_id
        self.ws.send(json.dumps({"id": want, "method": method, "params": params}))
        while True:
            reply = json.loads(self.ws.recv())
            if reply.get("id") == want:
                if "error" in reply:
                    raise OSError(f"{method}: {reply['error'].get('message')}")
                return reply.get("result", {})


def find_browser():
    wanted = os.environ.get("CHROME_PATH")
    for path in ([wanted] if wanted else []) + BROWSERS:
        if path and os.path.exists(path):
            return path
    return None


def token_works(url, token):
    env = dict(os.environ, MM_TOKEN=token, MM_URL=url)
    here = os.path.dirname(os.path.abspath(__file__))
    result = subprocess.run(
        [sys.executable, os.path.join(here, "mm.py"), "whoami"],
        env=env, capture_output=True, text=True,
    )
    return result.returncode == 0


def wait_for_port_file(profile, proc):
    path = os.path.join(profile, "DevToolsActivePort")
    deadline = time.time() + 30
    while time.time() < deadline:
        if proc.poll() is not None:
            return None
        try:
            with open(path) as f:
                lines = f.read().split("\n")
            if len(lines) >= 2 and lines[0].isdigit() and lines[1]:
                return int(lines[0]), lines[1]
        except OSError:
            pass
        time.sleep(0.2)
    return None


def main():
    if len(sys.argv) != 2 or not sys.argv[1].startswith("https://"):
        sys.exit("usage: chrome_login.py https://your-mattermost-host")
    url = sys.argv[1].rstrip("/")
    host = urllib.parse.urlparse(url).hostname

    browser = find_browser()
    if not browser:
        log("Chrome was not found (set CHROME_PATH to a Chrome-based browser).")
        return 2

    os.makedirs(PROFILE, mode=0o700, exist_ok=True)
    os.chmod(PROFILE, 0o700)
    try:
        os.remove(os.path.join(PROFILE, "DevToolsActivePort"))
    except OSError:
        pass

    proc = subprocess.Popen(
        [
            browser,
            f"--user-data-dir={PROFILE}",
            "--remote-debugging-port=0",
            "--no-first-run",
            "--no-default-browser-check",
            "--new-window",
            url,
        ],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    dev = None
    try:
        found = wait_for_port_file(PROFILE, proc)
        if not found:
            log("Could not start Chrome. Is another Chrome using the same login profile?")
            return 2
        port, path = found
        dev = Devtools(WebSocket("127.0.0.1", port, path))

        log("A Chrome window opened. Log in to Mattermost there; it closes by itself.")
        tried = set()
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            if proc.poll() is not None:
                log("The Chrome window was closed before logging in.")
                return 1
            cookies = dev.call("Storage.getCookies").get("cookies", [])
            for c in cookies:
                domain = c.get("domain", "").lstrip(".")
                if c.get("name") != "MMAUTHTOKEN" or not (host == domain or host.endswith("." + domain)):
                    continue
                token = c.get("value", "")
                if token in tried or not re.fullmatch(r"[a-z0-9]{26}", token):
                    continue
                tried.add(token)
                if token_works(url, token):
                    print(token)
                    return 0
            time.sleep(1)
        log("Timed out waiting for the login.")
        return 1
    except OSError as e:
        log(f"Chrome login failed: {e}")
        return 2
    finally:
        if dev:
            try:
                dev.call("Browser.close")
            except OSError:
                pass
            dev.ws.close()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    sys.exit(main())
