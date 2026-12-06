"""Generic pagination envelope (AGENTS.md §5.4)."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """One page of results plus the total number of matches."""

    items: list[T]
    total: int
    page: int
    page_size: int
