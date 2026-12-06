#!/bin/bash
# Save your Mattermost token to the macOS Keychain, after checking that it works.
set -eu
cd "$(dirname "$0")"

# Ask for the server address unless .config already has a real one.
url=$(sed -n 's/^MM_URL=//p' .config 2>/dev/null | tail -n 1)
if [ -z "${MM_URL:-}" ] && { [ -z "$url" ] || [ "$url" = "https://chat.example.com" ]; }; then
    printf 'Your Mattermost address (for example https://chat.example.com): '
    IFS= read -r url
    # Keep only https://host, so a pasted page address such as
    # https://chat.example.com/team/channels/town-square also works.
    if ! [[ $url =~ ^(https://[^[:space:]/]+) ]]; then
        echo "Expected an address starting with https://, like https://chat.example.com. Nothing was saved." >&2
        exit 1
    fi
    url=${BASH_REMATCH[1]}
    printf '# Do not put your token here.\nMM_URL=%s\n' "$url" > .config
    echo "Saved MM_URL=$url to .config."
fi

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
