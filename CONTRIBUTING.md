# Contributing

Issues and pull requests are welcome.

## Guidelines

- Keep the project **read-only**. Open an issue before proposing anything that
  writes to a server.
- Use the Python standard library only.
- Add or update tests for behaviour changes and run
  `python3 -m unittest discover -s tests -v`.
- Never include real tokens, server addresses, usernames or message content in
  code, tests, issues or logs. Use placeholders such as `chat.example.com`.

## Pull requests

Keep each one focused, describe what changed and why, and update the docs and
`CHANGELOG.md` when users are affected.
