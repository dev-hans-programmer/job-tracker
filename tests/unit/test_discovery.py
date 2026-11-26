from dataclasses import dataclass
from uuid import UUID

import pytest

from app.application.discovery import make_page
from app.domain.discovery import JobFilters, NewInterviewRound, PageRequest
from app.domain.errors import ValidationError


@dataclass(frozen=True)
class Item:
    id: UUID


def test_page_uses_last_visible_id_and_not_lookahead() -> None:
    first, second = Item(UUID(int=1)), Item(UUID(int=2))
    page = make_page([first, second], PageRequest(limit=1))
    assert page.items == (first,)
    assert page.next_after == first.id
    assert make_page([second], PageRequest(limit=1, after=first.id)).next_after is None
    assert make_page([], PageRequest()).next_after is None


def test_filters_and_round_name_are_normalized() -> None:
    assert JobFilters(q="  Acme%  ").q == "Acme%"
    assert NewInterviewRound(UUID(int=1), "  Panel  ").name == "Panel"
    with pytest.raises(ValidationError):
        NewInterviewRound(UUID(int=1), "   ")
    with pytest.raises(ValidationError):
        JobFilters(company="a\x00b")
    with pytest.raises(ValidationError):
        PageRequest(limit=101)
