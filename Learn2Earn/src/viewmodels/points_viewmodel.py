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

    def subscriptions(self) -> list[dict]:
        """Return the student's currently active premium subscriptions."""
        return self._repo.active_redemptions(self._store.current_user.id)

    def redeem(
        self,
        feature_key: str,
        duration: str = rewards.DEFAULT_DURATION,
    ) -> Result:
        """Spend points on a premium feature subscription."""
        feature = rewards.feature_by_key(feature_key)
        if feature is None:
            return Result.failure("That feature does not exist.")

        try:
            cost = feature.price_for(duration)
        except ValueError:
            return Result.failure("That subscription duration is invalid.")

        user = self._store.current_user

        try:
            self._repo.redeem(
                user.id,
                feature.key,
                cost,
                feature.name,
                duration,
            )
        except AlreadyRedeemedError:
            return Result.failure(f"{feature.name} is already unlocked and currently active.")
        except InsufficientPointsError:
            return Result.failure(
                f"You need {cost} Learn Points for {feature.name}. "
                f"You have {self.balance}."
            )

        self._repo.log_activity(
            user.id,
            "Feature unlocked",
            f"{feature.name} subscription ({duration})",
        )
        self._store.notify("points")
        return Result.success(
            f"{feature.name} activated for {dict(rewards.DURATIONS)[duration]}."
        )