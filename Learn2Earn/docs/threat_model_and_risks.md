# Threat model and risks

## Assets
- Account credentials and active sessions
- Student profile information and uploaded learning resources
- Review decisions, points, and administrator actions
- Encryption and audit-integrity keys

## Threats and current controls

| Threat | Existing/new control | Remaining risk |
|---|---|---|
| Password database disclosure | bcrypt; legacy PBKDF2 upgraded on successful login | Ensure dependency installation and test actual upgrade path |
| Account enumeration | Generic login error now used for unknown email and wrong password | Registration flow intentionally reports duplicate email; assess product policy separately |
| Repeated password guessing | Five-attempt, ten-minute account lockout | Unknown-email attempts are not tied to a durable account throttle; add IP/device throttling if deployed online |
| Stolen/replayed session | Random token; only token hash stored; expiry/revocation/active-account checks | Session token storage and UI lifecycle need integration review |
| Cross-student data access | RBAC ownership helper added | Not yet applied to every repository/service path; high priority |
| Privilege escalation | Central permission matrix added | Not yet enforced by all ViewModels |
| Self-approval | Separation-of-duties helper added | Must be wired into moderation workflow |
| Audit tampering | HMAC chain primitives added | No persistent chain or protected audit-key lifecycle yet |
| Database theft | Fernet field encryption utilities and fail-closed key loader | Sensitive fields are not yet encrypted at rest |
| Key loss/replacement | Existing DB + missing key causes fail-closed error | Back up keys securely and document recovery procedure |

## Risk priorities

1. **High:** enforce ownership and RBAC at service boundaries for every protected operation.
2. **High:** integrate field encryption and a migration plan before storing sensitive fields.
3. **High:** persist and verify HMAC audit records; protect the audit key separately.
4. **Medium:** add generic throttling for unknown-email login attempts.
5. **Medium:** test first-run admin setup and packaging from a clean machine/profile.
