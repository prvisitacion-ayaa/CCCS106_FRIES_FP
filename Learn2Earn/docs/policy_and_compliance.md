# Policy and compliance notes

This document records engineering controls; it is not a legal compliance certification.

## Account and access policy
- Passwords must be stored using bcrypt. Existing PBKDF2 accounts are upgraded after successful authentication.
- Login failures must not reveal whether an account exists.
- Five failed password attempts trigger a ten-minute lockout.
- Sessions expire after eight hours and must be revocable.
- Students may manage only their own protected resources.
- Administrators may perform administrative review and user-management actions.
- A submitter must not review or approve their own submission.

## Data handling
- Demo accounts and records must be fictional.
- Do not commit `.env`, database files, encryption keys, audit keys, or real student data.
- Use environment variables or a protected key store for production secrets.
- Do not silently regenerate a lost key for an existing encrypted database.

## Release policy
- The packaged application should contain application source under `src/` only; development docs, tests, scripts, and local secrets are not runtime payload.
- The packaged app must create its first administrator through the first-run administrator screen.
- Run authorization, authentication, migration, encryption, audit, and packaging tests before release.

## Current compliance status
Controls listed above are design requirements. RBAC enforcement, field encryption, persistent audit chaining, and a full release/pentest review remain incomplete. No claim of regulatory compliance or penetration-test certification is made.
