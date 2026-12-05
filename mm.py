#!/usr/bin/env python3
"""Read-only Mattermost CLI that acts as your own user. Standard library only.

Settings:
  MM_URL    e.g. https://chat.example.com; from the environment, otherwise from
            the .config file next to this script (copy example.config)
  MM_TOKEN  optional; otherwise read from the macOS Keychain item "mattermost-token"
"""
import argparse
import json
import os
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # Following a redirect would forward the token to wherever it points.
    def redirect_request(self, *args, **kwargs):
        return None


opener = urllib.request.build_opener(NoRedirect)


CONFIG_FILE = os.path.join(os.path.dirname(os.path.realpath(__file__)), ".config")


def read_config():
    """Parse KEY=VALUE lines; blank lines and # comments are ignored."""
    try:
        with open(CONFIG_FILE, encoding="utf-8") as file:
            lines = [line.strip() for line in file]
    except FileNotFoundError:
        return {}
    pairs = (line.split("=", 1) for line in lines
             if "=" in line and not line.startswith("#"))
    return {key.strip(): value.strip().strip("\"'") for key, value in pairs}


def setting(name):
    return os.environ.get(name) or read_config().get(name, "")


def get_token():
    if os.environ.get("MM_TOKEN"):
        return os.environ["MM_TOKEN"]
    try:
        return subprocess.run(
            ["security", "find-generic-password", "-s", "mattermost-token", "-w"],
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("No token: set MM_TOKEN or add the 'mattermost-token' Keychain item.")


def api(path, body=None):
    base = setting("MM_URL").rstrip("/")
    url = urllib.parse.urlparse(base)
    if url.scheme != "https" and url.hostname not in ("localhost", "127.0.0.1"):
        sys.exit("Set MM_URL to your server address, starting with https://")
    request = urllib.request.Request(
        base + "/api/v4" + path,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + get_token(),
                 "Content-Type": "application/json"},
    )
    try:
        with opener.open(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        hint = " (token invalid or expired)" if error.code == 401 else ""
        sys.exit(f"HTTP {error.code} on {path}{hint}")
    except urllib.error.URLError as error:
        sys.exit(f"Cannot reach server: {error.reason}")


def quote(value):
    return urllib.parse.quote(value, safe="")


def usernames(ids):
    ids = sorted(set(ids))
    if not ids:
        return {}
    return {u["id"]: u["username"] for u in api("/users/ids", ids)}


def teams():
    return api("/users/me/teams")


def my_channels():
    found = {}
    for team in teams():
        for channel in api(f"/users/me/teams/{team['id']}/channels"):
            found[channel["id"]] = channel
    return list(found.values())


def labelled_channels():
    """Return (label, channel) pairs; direct messages are labelled @username."""
    me = api("/users/me")["id"]
    channels = my_channels()
    other = {}
    for c in channels:
        if c["type"] == "D":
            parts = c["name"].split("__")
            other[c["id"]] = next((p for p in parts if p != me), me)
    names = usernames(other.values())
    return [("@" + names.get(other[c["id"]], "unknown") if c["id"] in other else c["name"], c)
            for c in channels]


def find_channel(wanted):
    if "/" in wanted:
        team, name = wanted.split("/", 1)
        return api(f"/teams/name/{quote(team)}/channels/name/{quote(name)}")["id"]
    matches = [c for label, c in labelled_channels() if label == wanted]
    if not matches:
        sys.exit(f"No channel '{wanted}'. Run the 'channels' command to list them.")
    if len(matches) > 1:
        options = ", ".join(c["id"] for c in matches)
        sys.exit(f"'{wanted}' exists in several teams. Use one of these ids: {options}")
    return matches[0]["id"]


def show(data, oldest_first=True):
    posts = [data["posts"][i] for i in data["order"]]
    posts.sort(key=lambda p: p["create_at"], reverse=not oldest_first)
    names = usernames(p["user_id"] for p in posts)
    for p in posts:
        when = datetime.fromtimestamp(p["create_at"] / 1000).strftime("%Y-%m-%d %H:%M")
        thread = p.get("root_id") or p["id"]
        text = p["message"].replace("\n", "\n    ")
        print(f"[{when}] {names.get(p['user_id'], 'unknown')} (thread {thread})\n    {text}")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Mattermost CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("whoami", help="check that the token works")
    sub.add_parser("channels", help="list your channels and direct messages")
    read = sub.add_parser("read", help="recent messages in a channel")
    read.add_argument("channel", help="channel name, team/channel, @username, or 26-character id")
    read.add_argument("-n", type=int, default=30, help="number of messages (max 200)")
    thread = sub.add_parser("thread", help="a whole thread")
    thread.add_argument("post_id")
    search = sub.add_parser("search", help="search messages in your teams")
    search.add_argument("terms", nargs="+")
    args = parser.parse_args(argv)

    if args.command == "whoami":
        print(api("/users/me")["username"])
    elif args.command == "channels":
        for label, c in sorted(labelled_channels(), key=lambda pair: pair[0]):
            print(f"{label}\t{c.get('display_name', '')}\t{c['id']}")
    elif args.command == "read":
        name = args.channel
        is_id = len(name) == 26 and name.isalnum()
        channel_id = name if is_id else find_channel(name)
        count = max(1, min(args.n, 200))
        show(api(f"/channels/{quote(channel_id)}/posts?per_page={count}"))
    elif args.command == "thread":
        show(api(f"/posts/{quote(args.post_id)}/thread"))
    elif args.command == "search":
        for team in teams():
            print(f"== {team['name']} ==")
            show(api(f"/teams/{team['id']}/posts/search",
                     {"terms": " ".join(args.terms), "is_or_search": False}),
                 oldest_first=False)


if __name__ == "__main__":
    main()
