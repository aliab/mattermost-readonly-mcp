# mattermost-readonly-mcp

[![CI](https://github.com/aliab/mattermost-readonly-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/aliab/mattermost-readonly-mcp/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

Read-only Mattermost access for AI agents (over MCP) and for your terminal,
using your own user account. No admin rights, plugin or server changes needed,
and no third-party Python packages.

> Unofficial project, not affiliated with or endorsed by Mattermost, Inc.

## Features

- **Read-only:** it has no command or tool that posts, edits or deletes.
- **Works as you:** it sees only what your account can see.
- **MCP server** over `stdio`, started on demand. No daemon, no open port.
- **CLI** for channels, direct messages, threads and search.
- **Token in the macOS Keychain**, not in a config file.

## Requirements

- Python 3.9 or later
- A Mattermost account, with a personal access token or session token
- macOS for Keychain login. Elsewhere, set the `MM_TOKEN` environment variable.

## Quick start

```bash
git clone https://github.com/aliab/mattermost-readonly-mcp.git
cd mattermost-readonly-mcp
cp -n example.config .config   # then set MM_URL
./login.sh                     # paste your token
python3 mm.py whoami
```

Add it to an MCP client, for example Claude Code:

```bash
claude mcp add --scope user mattermost -- python3 "$PWD/mm_mcp.py"
```

See [docs/setup.md](docs/setup.md) for getting a token, other clients and
troubleshooting.

## CLI usage

| Command | What it does |
|---|---|
| `python3 mm.py whoami` | Checks that the token works |
| `python3 mm.py channels` | Lists channels and direct messages |
| `python3 mm.py read myteam/town-square -n 20` | Recent messages in `team/channel` |
| `python3 mm.py read @username` | A direct message conversation |
| `python3 mm.py thread <post-id>` | A whole thread |
| `python3 mm.py search release notes` | Searches messages |

## MCP tools

| Tool | Arguments |
|---|---|
| `whoami` | none |
| `list_channels` | none |
| `read_channel` | `channel`, optional `limit` (1-200) |
| `read_thread` | `post_id` |
| `search_messages` | `terms` |

## Configuration

| Setting | Source |
|---|---|
| `MM_URL` | Environment variable, otherwise `.config` next to `mm.py` |
| `MM_TOKEN` | Environment variable, otherwise the Keychain item `mattermost-token` |

## Privacy and security

Anything an agent reads, including other people's messages, is sent to that
agent's provider. Make sure your organization allows this. Message text is
untrusted input: be careful when the same agent also has tools that can write or
send data. See [SECURITY.md](SECURITY.md).

## Development

```bash
python3 -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)
