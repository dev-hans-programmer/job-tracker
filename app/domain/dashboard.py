from collections.abc import Mapping
from dataclasses import dataclass

from app.domain.jobs import JobStatus


@dataclass(frozen=True, slots=True)
class ApplicationStatistics:
    applied: int
    interview: int
    offer: int
    rejected: int

    @classmethod
    def from_counts(cls, counts: Mapping[JobStatus, int]) -> "ApplicationStatistics":
        return cls(
            applied=counts.get(JobStatus.APPLIED, 0),
            interview=counts.get(JobStatus.INTERVIEW, 0),
            offer=counts.get(JobStatus.OFFER, 0),
            rejected=counts.get(JobStatus.REJECTED, 0),
        )

    @property
    def total(self) -> int:
        return self.applied + self.interview + self.offer + self.rejected
