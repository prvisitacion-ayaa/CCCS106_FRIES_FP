"""Load fictional demo students and notes into the local Learn2Earn database.

Run from the project root: python scripts/seed_demo.py
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data import paths  # noqa: E402
from data.repository import Repository  # noqa: E402
from data.seed import seed_demo_data  # noqa: E402


def main() -> None:
    repo = Repository.open(paths.database_path())
    try:
        inserted = seed_demo_data(repo)
        print("Demo data inserted." if inserted else "Demo data already exists; no changes made.")
    finally:
        repo.close()


if __name__ == "__main__":
    main()
