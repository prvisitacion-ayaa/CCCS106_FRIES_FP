"""Learn Points balance, history and premium feature redemption."""

from data.models import LedgerEntry
from data.repository import AlreadyRedeemedError, InsufficientPointsError, Repository
from viewmodels import rewards
from viewmodels.result import Result
from viewmodels.store import AppStore


class PointsViewModel:
    """Points rules for the logged-in student."""

    def __init__(self, repo: Repository, store: AppStore) -> None:
        self._repo = repo
        self._store = store

    @property
    def balance(self) -> int:
        """Current balance (derived from the ledger, never stored separately)."""
        return self._repo.balance(self._store.current_user.id)

    def history(self) -> list[LedgerEntry]:
        """Points transactions, newest first."""
        return self._repo.list_ledger(self._store.current_user.id)

    def unlocked_keys(self) -> set[str]:
        """Keys of the premium features the student owns."""
        return self._repo.redeemed_keys(self._store.current_user.id)

    def redeem(self, feature_key: str) -> Result:
        """Spend points on a premium feature."""
        feature = rewards.feature_by_key(feature_key)
        if feature is None:
            return Result.failure("That feature does not exist.")
        user = self._store.current_user
        try:
            self._repo.redeem(user.id, feature.key, feature.cost, feature.name)
        except AlreadyRedeemedError:
            return Result.failure(f"{feature.name} is already unlocked.")
        except InsufficientPointsError:
            return Result.failure(
                f"You need {feature.cost} Learn Points for {feature.name}. You have {self.balance}."
            )
        self._repo.log_activity(user.id, "Feature unlocked", feature.name)
        self._store.notify("points")
        return Result.success(f"{feature.name} unlocked.")
