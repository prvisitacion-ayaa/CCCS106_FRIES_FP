"""Learn2Earn Project Management Toolkit.

Checks planning estimates and risk-register calculations.
Uses only the Python standard library.
"""

import argparse
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / "docs" / "planning"


def read_csv(filename):
    path = PLANNING / filename
    if not path.is_file():
        raise FileNotFoundError(f"Missing planning file: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def check_pert():
    rows = read_csv("pert.csv")
    estimate_total = 0.0
    actual_total = 0.0
    missing_pert_inputs = []

    print("\nPERT / Effort Summary")
    print("-" * 65)

    for row in rows:
        estimate = float(row["estimated_hours"])
        actual = float(row["actual_hours"])
        variance = float(row["variance_hours"])

        calculated_variance = round(actual - estimate, 2)
        if calculated_variance != round(variance, 2):
            raise ValueError(
                f"Incorrect variance for {row['activity']}: "
                f"recorded {variance}, calculated {calculated_variance}"
            )

        estimate_total += estimate
        actual_total += actual

        if not all(
            row.get(field, "").strip()
            for field in (
                "optimistic_hours",
                "most_likely_hours",
                "pessimistic_hours",
            )
        ):
            missing_pert_inputs.append(row["activity"])

    print(f"Activities: {len(rows)}")
    print(f"Estimated effort: {estimate_total:.1f} hours")
    print(f"Actual effort:    {actual_total:.1f} hours")
    print(f"Overall variance: {actual_total - estimate_total:+.1f} hours")
    print("Variance checks: PASS")

    if missing_pert_inputs:
        print(
            "\nNOTICE: Three-point PERT inputs (O, M, P) are not "
            "available for these activities."
        )
        print("The recorded estimates are retained without recalculation.")
    else:
        print("\nThree-point PERT inputs are available for all activities.")
        for row in rows:
            o = float(row["optimistic_hours"])
            m = float(row["most_likely_hours"])
            p = float(row["pessimistic_hours"])
            expected = (o + 4 * m + p) / 6
            print(f"{row['activity']}: PERT expected = {expected:.2f} h")


def check_risks():
    rows = read_csv("risk.csv")
    errors = []

    print("\nRisk Register Validation")
    print("-" * 65)

    for row in rows:
        likelihood = int(row["likelihood"])
        impact = int(row["impact"])
        recorded = int(row["score"])
        calculated = likelihood * impact

        if not 1 <= likelihood <= 5 or not 1 <= impact <= 5:
            errors.append(f"{row['id']}: likelihood or impact outside 1-5")

        if recorded != calculated:
            errors.append(
                f"{row['id']}: recorded score {recorded}, "
                f"expected {calculated}"
            )

        print(
            f"{row['id']}: {likelihood} x {impact} = {calculated} "
            f"[{'PASS' if recorded == calculated else 'FAIL'}]"
        )

    if errors:
        raise ValueError("\n".join(errors))

    print(f"\nRisk scores verified: {len(rows)}")
    print("Risk validation: PASS")


def check_function_points():
    path = PLANNING / "function_points.json"
    if not path.is_file():
        raise FileNotFoundError(f"Missing planning file: {path}")

    data = json.loads(path.read_text(encoding="utf-8-sig"))
    print("\nFunction Point Assessment")
    print("-" * 65)
    print(f"Status: {data['status']}")
    print(f"Reason: {data['reason']}")
    print("No unsupported function-point total is reported.")


def main():
    parser = argparse.ArgumentParser(
        description="Validate Learn2Earn planning records."
    )
    parser.add_argument(
        "command",
        choices=["all", "pert", "risks", "function-points"],
        nargs="?",
        default="all",
    )
    args = parser.parse_args()

    if args.command in ("all", "pert"):
        check_pert()
    if args.command in ("all", "risks"):
        check_risks()
    if args.command in ("all", "function-points"):
        check_function_points()

    print("\nToolkit completed.")


if __name__ == "__main__":
    main()
