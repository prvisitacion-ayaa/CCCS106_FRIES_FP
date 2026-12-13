# Merge notes

This folder combines the API/database project with the security implementation.

## Merge decisions
- API/database project retained as the base, including the backend package, API client, existing views, and application tests.
- Security package (`auth`, `crypto`, `rbac`, `audit`) and security documentation/tests were added.
- Security versions of the SQLite database and repository were selected to include sessions and login lockout while retaining the existing application data methods.
- Security-aware authentication, views, and session store were retained; API login/logout wiring was restored in the authentication ViewModel.
- API-aware `main.py`, `factory.py`, and notes ViewModel were retained.
- API and security dependencies were combined.
- `.env`, virtual environments, caches, databases, logs, and Git metadata were excluded.

## Important verification note
This is a source-level integration, not a guarantee that every rubric item is complete. Run the full test suite and inspect failures before submission. The course specification permits either the API Option or State Option; the project must be checked against the chosen option. The existing synchronous API client should not be represented as satisfying the async API option without further implementation.
