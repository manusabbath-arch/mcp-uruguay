# Code review instructions

Focus only on bugs, regressions, security issues, and broken contracts. Skip style nits, naming preferences, and formatting (handled by linters).

- Flag any hardcoded secret, token, API key, credential, or private path.
- Flag breaking changes in public schemas, tool signatures, CLI flags, or data output contracts.
- Flag unvalidated external inputs, unhandled null/empty/NaN values, and missing error handling on network or file I/O.
- For bug fixes, check that a regression test covers the failing case.
- Keep comments concise and actionable, in Spanish or English matching the PR.
