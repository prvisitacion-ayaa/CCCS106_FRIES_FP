"""REQ-NF-PERF-01 and REQ-NF-PERF-02: measured response times on synthetic data."""

import random
import time

from data.models import NoteFields
from data.repository import Repository
from viewmodels.factory import build_viewmodels

WORDS = (
    "variable function loop list tuple dictionary class object network packet routing database "
    "query index algorithm sorting recursion stack queue tree graph compiler memory thread process"
).split()


def _seed(repo: Repository, owner_id: int, count: int) -> None:
    rng = random.Random(7)  # fixed seed: reproducible synthetic notes
    for i in range(count):
        body = " ".join(rng.choice(WORDS) for _ in range(120))
        note_id = repo.add_note(
            owner_id,
            NoteFields(
                title=f"Synthetic note {i}",
                subject=rng.choice(["Programming", "Networks", "Databases"]),
                topic="Synthetic",
                course="BSCS",
                level="1st Year",
                description="synthetic",
                content=body,
                file_name="",
            ),
        )
        repo.change_note_status(note_id, "Approved", "", 80.0, 15, ledger_delta=0, ledger_reason="")


def test_search_over_1000_approved_notes_p95_within_1_second(repo, student):
    """REQ-NF-PERF-01: 95% of searches over 1,000 approved notes finish within 1 s."""
    _seed(repo, student.id, 1000)
    vm = build_viewmodels(repo)
    vm.store.current_user = student
    queries = ["sorting algorithm", "database index query", "tree graph", "thread process memory"] * 5
    timings = []
    for query in queries:
        start = time.perf_counter()
        hits = vm.notes.search(query)
        timings.append(time.perf_counter() - start)
        assert hits
    timings.sort()
    p95 = timings[int(len(timings) * 0.95) - 1]
    assert p95 <= 1.0, f"p95 search time {p95:.3f}s exceeds 1 s"


def test_application_objects_start_within_2_seconds(tmp_path):
    """REQ-NF-PERF-02: opening the database and building all ViewModels takes at most 2 s."""
    start = time.perf_counter()
    repository = Repository.open(tmp_path / "startup.db")
    build_viewmodels(repository)
    elapsed = time.perf_counter() - start
    repository.close()
    assert elapsed <= 2.0, f"start-up took {elapsed:.3f}s"
