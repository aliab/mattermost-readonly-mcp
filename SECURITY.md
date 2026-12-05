# Security policy

## Reporting a vulnerability

Please report privately through GitHub: **Security > Report a vulnerability** on
this repository. Do not open a public issue, and never include a real token.

## Security model

- The token has the same access as your account (a session token is your full
  login). This tool only issues read requests, but anyone holding the token can
  do more. Revoke it if exposed.
- The token is sent to the host in `MM_URL`. Check that value before running.
- HTTPS is required except for localhost, and redirects are not followed.
- `login.sh` stores the token in the macOS Keychain. Other programs running as
  your user may be able to request it. The token is briefly visible in the
  process list while it is being saved.
- Message content is untrusted and may try to instruct an AI agent (prompt
  injection).
