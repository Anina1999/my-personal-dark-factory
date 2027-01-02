from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Finding(Contract):
    severity: Literal["blocking", "minor"]
    where: str
    problem: str
    reproduce: str = Field(min_length=1)


class Plan(Contract):
    ticket_id: str
    changes: list[str] = Field(min_length=1)
    tests: list[str] = Field(min_length=1)
    risks: list[str]


class Implementation(Contract):
    ticket_id: str
    commit: str


class Review(Contract):
    ticket_id: str
    target: str
    verdict: Literal["agreed", "changes", "blocked"]
    findings: list[Finding]
    evidence: list[str]

    @model_validator(mode="after")
    def check_verdict(self):
        has_blocking = any(f.severity == "blocking" for f in self.findings)

        if self.verdict == "agreed" and has_blocking:
            raise ValueError("agreed review has a blocking finding")

        return self


class Ticket(Contract):
    id: str
    goal: str
    criteria: list[str] = Field(min_length=1)
    depends_on: list[str]


class TicketList(Contract):
    items: list[Ticket] = Field(min_length=1)
    assumptions: list[str]

    @model_validator(mode="after")
    def check_order(self):
        earlier = []

        for ticket in self.items:
            if ticket.id in earlier:
                raise ValueError(f"{ticket.id} is repeated")

            for needed in ticket.depends_on:
                if needed not in earlier:
                    raise ValueError(
                        f"{ticket.id} depends on {needed}, which is not before it"
                    )

            earlier.append(ticket.id)

        return self


class ManagerDecision(Contract):
    ticket_id: str
    reason: str
    decision: Literal["author", "reviewer", "blocked"]


class Claim(Contract):
    text: str
    evidence: list[str] = Field(min_length=1)
    confidence: Literal["confirmed", "inferred"]


class ProjectProfile(Contract):
    purpose: list[Claim]
    structure: list[Claim]
    conventions: list[Claim]
    working: list[Claim]
    unfinished: list[Claim]
    risks: list[Claim]
    build_command: str | None
    test_command: str | None
    baseline_commit: str
    assumptions: list[str]


class AuditReport(Contract):
    findings: list[Finding]
    evidence: list[str]


class BlockedTicket(Contract):
    ticket_id: str
    reason: str = Field(min_length=1)


class RejectedReview(Contract):
    review: Review
    reason: str


class FailedAttempt(Contract):
    step: str
    reason: str = Field(min_length=1)


class Report(Contract):
    status: Literal["done", "blocked"]
    summary: str
    blocked_tickets: list[BlockedTicket]
    rejected_reviews: list[RejectedReview]
    open_findings: list[Finding]
    suggestions: list[str]
    failed_attempts: list[FailedAttempt]

    @model_validator(mode="after")
    def check_status(self):
        if self.status == "done" and self.blocked_tickets:
            raise ValueError("done report has blocked tickets")

        if self.status == "done" and self.open_findings:
            raise ValueError("done report has open findings")

        return self
