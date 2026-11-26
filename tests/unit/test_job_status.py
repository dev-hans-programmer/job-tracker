from decimal import Decimal
from itertools import product

import pytest

from app.domain.errors import InvalidStateError, ValidationError
from app.domain.jobs import JobStatus, NewJob, validate_transition


@pytest.mark.parametrize(("current", "target"), list(product(JobStatus, repeat=2)))
def test_status_progression(current: JobStatus, target: JobStatus) -> None:
    sequence = list(JobStatus)
    if sequence.index(target) == sequence.index(current) + 1:
        validate_transition(current, target)
    else:
        with pytest.raises(InvalidStateError):
            validate_transition(current, target)


@pytest.mark.parametrize("value", ["-0.01", "1.001", "10000000000", "NaN", "Infinity"])
def test_invalid_salary(value: str) -> None:
    with pytest.raises(ValidationError):
        NewJob("Acme", "Engineer", salary=Decimal(value))


def test_salary_is_exact_and_optional() -> None:
    assert NewJob("Acme", "Engineer").salary is None
    assert str(NewJob("Acme", "Engineer", salary=Decimal("123.4")).salary) == "123.40"
