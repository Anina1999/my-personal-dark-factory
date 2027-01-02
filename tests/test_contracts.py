import pytest
from pydantic import ValidationError

from factory.contracts import (
    AuditReport,
    BlockedTicket,
    Claim,
    FailedAttempt,
    Finding,
    Implementation,
    ManagerDecision,
    Plan,
    ProjectProfile,
    RejectedReview,
    Report,
    Review,
    Ticket,
    TicketList,
)

VALID_FINDING = {
    "severity": "blocking",
    "where": "src/login.py:42",
    "problem": "Empty password is accepted",
    "reproduce": "uv run pytest tests/test_login.py",
}


def test_finding_accepts_valid_data():
    finding = Finding(**VALID_FINDING)

    assert finding.severity == "blocking"
    assert finding.where == "src/login.py:42"


def test_finding_rejects_unknown_severity():
    with pytest.raises(ValidationError, match="severity"):
        Finding(**{**VALID_FINDING, "severity": "huge"})


def test_finding_requires_reproduce():
    data = {**VALID_FINDING}
    del data["reproduce"]

    with pytest.raises(ValidationError, match="reproduce"):
        Finding(**data)


def test_finding_rejects_unknown_field():
    with pytest.raises(ValidationError, match="color"):
        Finding(**VALID_FINDING, color="red")


VALID_PLAN = {
    "ticket_id": "T1",
    "changes": ["Rejects empty passwords in src/login.py"],
    "tests": ["Empty passwords return an error"],
    "risks": [],
}


def test_plan_accepts_valid_data():
    plan = Plan(**VALID_PLAN)

    assert plan.ticket_id == "T1"
    assert plan.risks == []


@pytest.mark.parametrize("field", ["changes", "tests"])
def test_plan_rejects_empty_list(field):
    with pytest.raises(ValidationError, match="at least 1 item"):
        Plan(**{**VALID_PLAN, field: []})


def test_implementation_accepts_valid_data():
    implementation = Implementation(ticket_id="T1", commit="74ea802")

    assert implementation.commit == "74ea802"


def test_implementation_requires_commit():
    with pytest.raises(ValidationError, match="commit"):
        Implementation(ticket_id="T1")


VALID_REVIEW = {
    "ticket_id": "T1",
    "target": "74ea802",
    "verdict": "changes",
    "findings": [VALID_FINDING],
    "evidence": ["runs/demo/checks.log"],
}


def test_review_turns_findings_into_objects():
    review = Review(**VALID_REVIEW)

    assert review.findings[0].severity == "blocking"


def test_review_rejects_agreed_with_blocking_finding():
    with pytest.raises(ValidationError, match="blocking finding"):
        Review(**{**VALID_REVIEW, "verdict": "agreed"})


def test_review_accepts_agreed_with_minor_finding():
    minor = {**VALID_FINDING, "severity": "minor"}
    review = Review(**{**VALID_REVIEW, "verdict": "agreed", "findings": [minor]})

    assert review.verdict == "agreed"


VALID_TICKET = {
    "id": "T2",
    "goal": "show an error for a wrong password",
    "criteria": ["A wrong password returns status 401"],
    "depends_on": ["T1"],
}


def test_ticket_accepts_valid_data():
    ticket = Ticket(**VALID_TICKET)

    assert ticket.depends_on == ["T1"]


def test_ticket_requires_criteria():
    with pytest.raises(ValidationError, match="at least 1 item"):
        Ticket(**{**VALID_TICKET, "criteria": []})


def test_tickets_contains_ticket_objects():
    first_ticket = {**VALID_TICKET, "depends_on": []}
    ticket_list = TicketList(items=[first_ticket], assumptions=[])

    assert ticket_list.items[0].id == "T2"


def test_ticket_list_rejects_empty_items():
    with pytest.raises(ValidationError, match="at least 1 item"):
        TicketList(items=[], assumptions=[])


@pytest.mark.parametrize("decision", ["author", "reviewer", "blocked"])
def test_manager_decision_accepts_known_decisions(decision):
    manager_decision = ManagerDecision(
        ticket_id="T2", decision=decision, reason="The test proves it"
    )

    assert manager_decision.decision == decision


def test_manager_decision_rejects_unknown_decision():
    with pytest.raises(ValidationError, match="decision"):
        ManagerDecision(ticket_id="T2", decision="maybe", reason="Not sure")


VALID_CLAIM = {
    "text": "The app stores users in SQLite",
    "evidence": ["src/db.py:12"],
    "confidence": "confirmed",
}

VALID_PROFILE = {
    "purpose": [VALID_CLAIM],
    "structure": [],
    "conventions": [],
    "working": [],
    "unfinished": [],
    "risks": [],
    "build_command": None,
    "test_command": "uv run pytest",
    "baseline_commit": "74ea802",
    "assumptions": [],
}


def test_claim_accepts_valid_data():
    claim = Claim(**VALID_CLAIM)

    assert claim.confidence == "confirmed"


def test_claim_requires_evidence():
    with pytest.raises(ValidationError, match="at least 1 item"):
        Claim(**{**VALID_CLAIM, "evidence": []})


def test_project_profile_accepts_missing_build_command():
    profile = ProjectProfile(**VALID_PROFILE)

    assert profile.build_command is None
    assert profile.purpose[0].evidence == ["src/db.py:12"]


def test_project_profile_requires_test_command_field():
    data = {**VALID_PROFILE}
    del data["test_command"]

    with pytest.raises(ValidationError, match="test_command"):
        ProjectProfile(**data)


VALID_REPORT = {
    "status": "done",
    "summary": "All 3 tickets are merged",
    "blocked_tickets": [],
    "rejected_reviews": [],
    "open_findings": [],
    "suggestions": ["Add a password reset page"],
    "failed_attempts": [],
}


BLOCKED_TICKET = {"ticket_id": "T2", "reason": "No API key"}


def test_audit_report_contains_finding_objects():
    audit = AuditReport(findings=[VALID_FINDING], evidence=["runs/demo/osv.json"])

    assert audit.findings[0].severity == "blocking"


def test_report_accepts_done():
    report = Report(**VALID_REPORT)

    assert report.status == "done"


def test_report_rejects_done_with_blocked_tickets():
    with pytest.raises(ValidationError, match="blocked tickets"):
        Report(**{**VALID_REPORT, "blocked_tickets": [BLOCKED_TICKET]})


def test_report_accepts_blocked_with_blocked_tickets():
    data = {**VALID_REPORT, "status": "blocked", "blocked_tickets": [BLOCKED_TICKET]}

    report = Report(**data)

    assert report.blocked_tickets[0].reason == "No API key"


def test_report_accepts_blocked_without_blocked_tickets():
    report = Report(**{**VALID_REPORT, "status": "blocked"})

    assert report.status == "blocked"


def test_finding_rejects_empty_reproduce():
    with pytest.raises(ValidationError, match="at least 1 character"):
        Finding(**{**VALID_FINDING, "reproduce": ""})


def test_ticket_list_accepts_a_dependency_on_an_earlier_ticket():
    first = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=[])
    second = Ticket(id="T2", goal="README", criteria=["OK"], depends_on=["T1"])

    ticket_list = TicketList(items=[first, second], assumptions=[])

    assert len(ticket_list.items) == 2


def test_ticket_list_rejects_a_dependency_on_a_later_ticket():
    first = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=["T2"])
    second = Ticket(id="T2", goal="README", criteria=["OK"], depends_on=[])

    with pytest.raises(ValidationError, match="T1 depends on T2"):
        TicketList(items=[first, second], assumptions=[])


def test_ticket_list_rejects_a_repeated_id():
    ticket = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=[])

    with pytest.raises(ValidationError, match="T1 is repeated"):
        TicketList(items=[ticket, ticket], assumptions=[])


def test_blocked_ticket_requires_a_reason():
    with pytest.raises(ValidationError, match="at least 1 character"):
        BlockedTicket(ticket_id="T2", reason="")


def test_report_rejects_done_with_open_findings():
    with pytest.raises(ValidationError, match="open findings"):
        Report(**{**VALID_REPORT, "open_findings": [VALID_FINDING]})


@pytest.mark.parametrize(
    "contract",
    [
        Finding,
        Plan,
        Implementation,
        Review,
        Ticket,
        TicketList,
        ManagerDecision,
        Claim,
        ProjectProfile,
        AuditReport,
        BlockedTicket,
        RejectedReview,
        FailedAttempt,
        Report,
    ],
)
def test_every_field_is_required(contract):
    optional = [
        name for name, field in contract.model_fields.items() if not field.is_required()
    ]

    assert optional == []


def test_review_rejects_unknown_verdict():
    with pytest.raises(ValidationError, match="verdict"):
        Review(**{**VALID_REVIEW, "verdict": "maybe"})


def test_report_rejects_unknown_status():
    with pytest.raises(ValidationError, match="status"):
        Report(**{**VALID_REPORT, "status": "almost done"})


def test_claim_accepts_inferred():
    claim = Claim(**{**VALID_CLAIM, "confidence": "inferred"})

    assert claim.confidence == "inferred"


def test_claim_rejects_unknown_confidence():
    with pytest.raises(ValidationError, match="confidence"):
        Claim(**{**VALID_CLAIM, "confidence": "maybe"})


def test_review_rejects_agreed_with_minor_and_blocking_findings():
    minor = {**VALID_FINDING, "severity": "minor"}
    data = {**VALID_REVIEW, "verdict": "agreed", "findings": [minor, VALID_FINDING]}

    with pytest.raises(ValidationError, match="blocking finding"):
        Review(**data)


def test_ticket_list_rejects_a_ticket_that_needs_itself():
    ticket = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=["T1"])

    with pytest.raises(ValidationError, match="T1 depends on T1"):
        TicketList(items=[ticket], assumptions=[])


def test_ticket_list_checks_every_dependency():
    first = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=[])
    second = Ticket(id="T2", goal="README", criteria=["OK"], depends_on=["T1", "T9"])

    with pytest.raises(ValidationError, match="T2 depends on T9"):
        TicketList(items=[first, second], assumptions=[])


def test_ticket_list_finds_a_repeated_id_further_back():
    first = Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=[])
    second = Ticket(id="T2", goal="README", criteria=["OK"], depends_on=[])

    with pytest.raises(ValidationError, match="T1 is repeated"):
        TicketList(items=[first, second, first], assumptions=[])
