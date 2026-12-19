# Setup: log in and connect your AI agents

Requirements: macOS, Python 3, and a Mattermost account.

## 1. Get the code

```bash
git clone https://github.com/aliab/mattermost-readonly-mcp.git
cd mattermost-readonly-mcp
```

`login.sh` asks for your Mattermost address the first time and saves it to
`.config`. To set it yourself instead, `cp example.config .config` and edit
`MM_URL`.

## 2. Log in

```bash
./login.sh
```

The first time, it asks for your Mattermost address; paste any page address
from your browser, it keeps only the `https://host` part. Then a Chrome window
opens on Mattermost. Log in as usual (SSO and 2FA work). When the login
finishes, the script takes the session token, checks it against the server,
saves it to the Keychain and closes the window. You do nothing else.

It uses its own Chrome profile (in
`~/Library/Application Support/mattermost-readonly-mcp/chrome-profile`), so your
normal browser is untouched, and next time you are often still logged in and the
window closes at once. Run it again whenever you get HTTP 401. If macOS asks for
Keychain access, allow it only for a request you started.

This token is your full login session: check that company policy allows using
it in a script. It stops working when you log out or the session expires.
Requires Google Chrome (or set `CHROME_PATH` to another Chrome-based browser).

### Pasting a token by hand

`./login.sh --paste` skips the browser and asks for a token; this is also the
fallback when Chrome is not found. Use a personal access token (long-lived):
Avatar > Profile > Security > Personal Access Tokens > Create, and copy the
**Access Token**, not the Token ID. If the option is missing, ask your admin.
Or copy the `MMAUTHTOKEN` cookie value from your browser's developer tools
(Application > Cookies), not `MMCSRF` or `MMUSERID`.

## 3. Connect your agents

Log in once; every agent on this Mac uses the same token. Add only the agents you
want to give access to your messages. Run the commands below from the repository
folder. In JSON examples, replace `/path/to` with the real location, and
`/opt/homebrew/bin/python3` with the output of `which python3` if it differs.

### Claude Code

```bash
claude mcp add --scope user mattermost -- /opt/homebrew/bin/python3 "$PWD/mm_mcp.py"
```

Check with `claude mcp list`.

### Codex CLI

```bash
codex mcp add mattermost -- /opt/homebrew/bin/python3 "$PWD/mm_mcp.py"
```

Check with `codex mcp list`.

### VS Code

```bash
code --add-mcp '{"name":"mattermost","command":"/opt/homebrew/bin/python3","args":["/path/to/mattermost-readonly-mcp/mm_mcp.py"]}'
```

If the `code` command is not installed, run **MCP: Open User Configuration** from
the Command Palette and add:

```json
{
  "servers": {
    "mattermost": {
      "type": "stdio",
      "command": "/opt/homebrew/bin/python3",
      "args": ["/path/to/mattermost-readonly-mcp/mm_mcp.py"]
    }
  }
}
```

### Claude Desktop, Cursor and other MCP clients

Most clients accept this format. Claude Desktop: Settings > Developer > Edit
Config. Cursor: `~/.cursor/mcp.json`. Restart the app afterwards.

```json
{
  "mcpServers": {
    "mattermost": {
      "command": "/opt/homebrew/bin/python3",
      "args": ["/path/to/mattermost-readonly-mcp/mm_mcp.py"]
    }
  }
}
```

If the file already has `mcpServers`, add only the `mattermost` entry inside it.

Web-based assistants (claude.ai in a browser, ChatGPT) cannot start a local
server, so they cannot use this one.

Client configuration formats change; check your client's documentation if a step
does not match.

## Does a server run all the time?

No. This is a `stdio` MCP server. Each agent starts `mm_mcp.py` as its own child
process when it needs it and talks to it over standard input and output. It
opens no network port, installs no background service, and exits when the agent
closes it. With several agents open you may see several processes:

```bash
pgrep -fl mm_mcp.py
```

## Tools

| Tool | What it does |
|---|---|
| `whoami` | Shows the logged-in user |
| `list_channels` | Lists channels and direct messages |
| `read_channel` | Recent messages in a channel |
| `read_thread` | A whole thread |
| `search_messages` | Searches your teams |

All tools are read-only.

## Troubleshooting

| Problem | Fix |
|---|---|
| `HTTP 401` | Token expired or wrong: run `./login.sh` |
| `No token` | Run `./login.sh` |
| `Set MM_URL ...` | Run `./login.sh`, or set `MM_URL` in `.config` |
| Agent cannot start the server | Use full paths for Python and `mm_mcp.py` |
| Moved the folder | Add the server again with the new path |

## Sharing with teammates

Share the repository, never your token or `.config`. Each person logs in with
their own token. Whatever an agent reads is sent to that agent's provider, so
check company policy first. On Linux or Windows there is no Keychain: `mm.py`
reads `MM_TOKEN` from the environment instead (untested there), and `login.sh`
does not apply.
