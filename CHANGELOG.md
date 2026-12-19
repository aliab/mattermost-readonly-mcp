# Changelog

This project follows [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed

- `login.sh` opens Chrome, waits for you to log in, saves the token to the Keychain and closes the window. `./login.sh --paste` keeps the old paste flow.

## [0.1.0]

### Added

- Read-only CLI: `whoami`, `channels`, `read`, `thread`, `search`.
- MCP server over `stdio` with the matching tools.
- `login.sh` to verify a token and save it to the macOS Keychain.
