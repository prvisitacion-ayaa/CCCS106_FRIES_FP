
"""Learn Points rules and the premium feature catalog (no Flet imports)."""

from dataclasses import dataclass

BASE_APPROVAL_POINTS = 10
QUALITY_BONUS_POINTS = 5
QUALITY_BONUS_THRESHOLD = 70.0

FREE_SAVE_LIMIT = 5
EXPANDED_SAVE_LIMIT = 20

FEATURE_FILTERS = "enhanced_filters"
FEATURE_SAVED = "expanded_saved"
FEATURE_PRIORITY = "priority_review"

DURATIONS = (
    ("1_week", "1 Week"),
    ("1_month", "1 Month"),
    ("3_months", "3 Months"),
    ("6_months", "6 Months"),
    ("1_year", "1 Year"),
)

DEFAULT_DURATION = "1_week"


@dataclass(frozen=True)
class PremiumFeature:
    """A feature that can be unlocked with Learn Points."""

    key: str
    name: str
    description: str
    prices: tuple[int, int, int, int, int]
    icon: str

    @property
    def cost(self) -> int:
        """Default one-week price, retained for compatibility."""
        return self.price_for(DEFAULT_DURATION)

    def price_for(self, duration: str) -> int:
        """Get the price for a selected subscription duration."""
        duration_keys = [key for key, _label in DURATIONS]
        if duration not in duration_keys:
            raise ValueError(f"Unknown subscription duration: {duration}")
        return self.prices[duration_keys.index(duration)]


FEATURES = (
    PremiumFeature(
        FEATURE_FILTERS,
        "Enhanced Resource Filters",
        "Filter Browse Notes by subject and year level.",
        (49, 149, 379, 649, 1099),
        "FILTER_ALT",
    ),
    PremiumFeature(
        FEATURE_SAVED,
        "Expanded Saved Resources",
        f"Save up to {EXPANDED_SAVE_LIMIT} notes instead of {FREE_SAVE_LIMIT}.",
        (75, 229, 569, 979, 1649),
        "BOOKMARK_ADDED",
    ),
    PremiumFeature(
        FEATURE_PRIORITY,
        "Priority Review Queue",
        "Your submitted notes appear first in the moderator's queue.",
        (100, 299, 749, 1299, 2199),
        "BOLT",
    ),
)


def points_for_approval(accuracy_score: float) -> int:
    """Points awarded when a note is approved: a base amount plus a quality bonus."""
    bonus = QUALITY_BONUS_POINTS if accuracy_score >= QUALITY_BONUS_THRESHOLD else 0
    return BASE_APPROVAL_POINTS + bonus


def feature_by_key(key: str) -> PremiumFeature | None:
    """Look up a catalog entry."""
    return next((f for f in FEATURES if f.key == key), None)
