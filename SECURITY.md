# Security policy

## Reporting a vulnerability
Please **do not** open a public issue for security problems. Use **Security → Report a vulnerability** on the GitHub repository to send a private report. Include the FLINT version (`flint version`), what you did and what happened. We aim to reply within a week.

## Good to know
* The `web` module listens on `127.0.0.1` by default, so only your own computer can connect. Binding to `0.0.0.0` is an explicit choice.
* `web.template` escapes HTML by default; `{{{ raw }}}` does not. Static folders cannot be escaped with `..`.
* FLINT programs have the same permissions as the person running them, like any script. Only run programs you trust.
* Release installers ship with a SHA-256 file; `install.ps1` verifies it before running the installer.

## Supported versions
Only the latest release receives fixes while FLINT is in alpha.
