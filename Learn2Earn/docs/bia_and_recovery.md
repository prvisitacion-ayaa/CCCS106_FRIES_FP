# Business impact analysis and recovery

## Critical functions
1. Sign-in and session validation
2. Student note creation and retrieval
3. Administrator review and approval
4. Points ledger and account administration

## Impact of failure

| Failure | Impact | Recovery priority |
|---|---|---|
| SQLite database unavailable/corrupt | Application workflows unavailable; records at risk | Critical |
| Encryption key unavailable after field encryption is enabled | Protected fields cannot be decrypted | Critical; fail closed |
| Audit key unavailable | Audit integrity cannot be verified | High; preserve records and investigate |
| Email service unavailable | Registration/password recovery delayed | Medium |
| Recommender unavailable | Recommendations degrade; core note workflow should remain usable | Low |

## Backup and recovery procedure
- Stop application writes before making a consistent SQLite backup.
- Back up the database and any encryption/audit keys as separate protected assets.
- Store encrypted backups in access-controlled storage; test restore on an isolated copy.
- Record key identifiers/versions, not key values, in operational documentation.
- Never generate a replacement encryption key to recover an existing encrypted database.
- After restore, verify database integrity, session revocation policy, audit-chain validity, and sample record readability.

## Recovery objectives
No approved RTO/RPO values were present in the supplied project. The project owner must define them based on deployment needs before release; do not invent service-level commitments.
