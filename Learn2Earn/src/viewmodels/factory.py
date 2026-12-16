
"""Wires the repository, services and ViewModels together in one place."""

import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from data.repository import Repository
from services.accuracy import AccuracyEvaluator
from services.api_client import APIClient
from services.mailer import Mailer
from services.recommender import Recommender
from viewmodels.accuracy_viewmodel import AccuracyViewModel
from viewmodels.auth_viewmodel import AuthViewModel
from viewmodels.moderation_viewmodel import ModerationViewModel
from viewmodels.notes_viewmodel import NotesViewModel
from viewmodels.points_viewmodel import PointsViewModel
from viewmodels.preferences_viewmodel import PreferencesViewModel
from viewmodels.store import AppStore
from viewmodels.summary_viewmodel import SummaryViewModel
from viewmodels.workflow import WorkflowService


@dataclass
class ViewModels:
    """Every ViewModel plus the shared store, handed to the views."""

    store: AppStore
    auth: AuthViewModel
    notes: NotesViewModel
    moderation: ModerationViewModel
    points: PointsViewModel
    accuracy: AccuracyViewModel
    summary: SummaryViewModel
    prefs: PreferencesViewModel
    repo: Repository


def build_viewmodels(
    repo: Repository,
    uploads_dir: Path | None = None,
    mailer: Mailer | None = None,
    clock: Callable[[], float] = time.time,
) -> ViewModels:
    """Create the object graph used by the running app and by the tests."""
    store = AppStore()
    evaluator = AccuracyEvaluator()
    workflow = WorkflowService(repo, store, evaluator)

    api_client = (
        APIClient()
        if os.getenv("LEARN2EARN_API_URL", "").strip()
        else None
    )

    return ViewModels(
        store=store,
        auth=AuthViewModel(
            repo,
            store,
            mailer,
            clock,
            api_client,
        ),
        notes=NotesViewModel(
            repo,
            store,
            Recommender(),
            workflow,
            uploads_dir,
            api_client=api_client,
        ),
        moderation=ModerationViewModel(repo, store, workflow, evaluator),
        points=PointsViewModel(repo, store),
        accuracy=AccuracyViewModel(repo, store, evaluator),
        summary=SummaryViewModel(repo, store),
        prefs=PreferencesViewModel(repo, store),
        repo=repo,
    )
