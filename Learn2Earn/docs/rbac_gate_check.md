# RBAC gate check

## Current implementation status (review of supplied ZIP)

- [x] `src/security/rbac.py` exists with centralized student/admin permission policy, deny-by-default checks, ownership helper, and submitter/reviewer separation helper.
- [x] Role/permission matrix tests added in `tests/test_rbac.py`.
- [ ] Route every protected operation through service-layer authorization. Existing ViewModels still call repository methods directly; the new policy helpers are not yet wired through all use cases.
- [ ] Enforce ownership on every note/file read, update, delete, and download path.
- [ ] Enforce reviewer/approver identity restrictions in the moderation workflow and persist the reviewer identity.
- [ ] Add integration tests proving denied operations do not reach repository writes.

## Policy matrix

| Operation | Student | Administrator |
|---|---:|---:|
| Read/update own profile | Allow | Allow |
| Create note | Allow | Deny by default |
| Read/update/delete own note | Allow | Deny by default |
| Read all notes | Deny | Allow |
| Review/approve notes | Deny | Allow |
| Read/manage users | Deny | Allow |
| Read audit records | Deny | Allow |

This is the initial policy baseline. If product requirements need administrators to create notes or students to read public approved notes, add narrowly scoped permissions and tests rather than bypassing the policy.

## Gate decision

**Not yet passed.** Unit policy exists, but integration into every protected application operation remains a required gate. Run `python -m pytest tests/test_rbac.py` after installing project dependencies.
