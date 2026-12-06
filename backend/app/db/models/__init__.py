"""ORM models. Importing this package registers every table on `Base.metadata`."""

from app.db.models.feedback import Feedback
from app.db.models.model_version import ModelVersion
from app.db.models.movie import Movie
from app.db.models.rating import Rating
from app.db.models.recommendation_log import RecommendationLog
from app.db.models.refresh_token import RefreshToken
from app.db.models.user import User
from app.db.models.watchlist import WatchlistItem

__all__ = [
    "Feedback",
    "ModelVersion",
    "Movie",
    "Rating",
    "RecommendationLog",
    "RefreshToken",
    "User",
    "WatchlistItem",
]
