#!/bin/bash
# Save your Mattermost token to the macOS Keychain, after checking that it works.
set -eu
cd "$(dirname "$0")"

[ -f .config ] || { cp example.config .config; echo "Created .config. Set MM_URL in it, then run this again."; exit 1; }

printf 'Paste your Mattermost token (nothing will show), then press Enter: '
IFS= read -rs token
echo

if ! [[ $token =~ ^[a-z0-9]{26}$ ]]; then
    echo "That is not a Mattermost token: expected 26 letters and digits, got ${#token} characters. Nothing was saved." >&2
    exit 1
fi

if ! user=$(MM_TOKEN="$token" python3 mm.py whoami); then
    echo "The token was not accepted. Nothing was saved." >&2
    exit 1
fi

security add-generic-password -U -a "$USER" -s mattermost-token -w "$token"
echo "Logged in as $user. Token saved to the Keychain."
