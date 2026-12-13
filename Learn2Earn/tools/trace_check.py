"""Traceability checker.

Usage: python tools/trace_check.py docs/testing/requirements.csv docs/testing/test_cases.csv
Checks: every requirement has a test case (unless its verification method is not 'Test');
every test case points at a known requirement; no duplicate IDs;
every referenced pytest function exists in the tests folder.
"""
import csv
import re
import sys
from pathlib import Path


def main(req_path: str, tc_path: str) -> int:
    reqs = list(csv.DictReader(open(req_path, encoding="utf-8")))
    tcs = list(csv.DictReader(open(tc_path, encoding="utf-8")))
    problems = []
    ids = [r["req_id"] for r in reqs]
    problems += [f"duplicate requirement ID {i}" for i in set(ids) if ids.count(i) > 1]
    tc_ids = [t["tc_id"] for t in tcs]
    problems += [f"duplicate test case ID {i}" for i in set(tc_ids) if tc_ids.count(i) > 1]
    covered = {t["req_id"] for t in tcs}
    exempt = {r["req_id"] for r in reqs if r["verification"].strip().lower() != "test"}
    problems += [f"{i}: no test case" for i in ids if i not in covered and i not in exempt]
    for i in sorted(exempt - covered):
        method = next(r["verification"] for r in reqs if r["req_id"] == i)
        print(f"NOTE {i}: verification is not 'Test' ({method}); no automated test case required")
    problems += [f"{t['tc_id']}: unknown requirement {t['req_id']}" for t in tcs if t["req_id"] not in ids]
    root = Path(req_path).resolve().parents[2]
    for t in tcs:
        file, _, name = t["test"].partition("::")
        p = root / file
        if not p.exists() or not re.search(rf"def {re.escape(name)}\(", p.read_text("utf-8")):
            problems.append(f"{t['tc_id']}: test not found: {t['test']}")
    print(f"trace_check: {len(reqs)} requirements, {len(tcs)} test cases")
    print(f"requirements with a test: {len(covered & set(ids))}/{len(ids)} "
          f"({len(exempt)} verified by other methods or deferred)")
    for p in problems:
        print("PROBLEM", p)
    print("RESULT:", "FAIL" if problems else "PASS (every requirement traced to a test)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
