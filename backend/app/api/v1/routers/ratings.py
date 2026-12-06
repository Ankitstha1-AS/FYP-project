"""The signed-in user's movie ratings."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import get_current_user, get_rating_service
from app.db.models import User
from app.schemas.pagination import Page
from app.schemas.rating import RatedMovie, RatingIn, RatingOut
from app.services.rating import RatingService

router = APIRouter(prefix="/ratings", tags=["ratings"])

CurrentUser = Annotated[User, Depends(get_current_user)]
Service = Annotated[RatingService, Depends(get_rating_service)]


@router.get("", response_model=Page[RatedMovie])
def list_ratings(
    user: CurrentUser,
    service: Service,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> Page[RatedMovie]:
    """List the current user's ratings, most recently changed first."""
    return service.list(user.id, page, page_size)


@router.put("/{movie_id}", response_model=RatingOut)
def put_rating(
    movie_id: int, body: RatingIn, response: Response, user: CurrentUser, service: Service
) -> RatingOut:
    """Create (201) or update (200) the current user's rating of a movie."""
    rating, created = service.upsert(user.id, movie_id, body.score)
    response.status_code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
    return RatingOut.model_validate(rating)


@router.get("/{movie_id}", response_model=RatingOut)
def get_rating(movie_id: int, user: CurrentUser, service: Service) -> RatingOut:
    """Return the current user's rating of a movie."""
    return RatingOut.model_validate(service.get(user.id, movie_id))


@router.delete("/{movie_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rating(movie_id: int, user: CurrentUser, service: Service) -> None:
    """Delete the current user's rating of a movie."""
    service.delete(user.id, movie_id)
