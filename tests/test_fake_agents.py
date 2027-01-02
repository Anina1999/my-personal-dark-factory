import asyncio

import pytest
from pydantic import ValidationError

from factory.agents.fake import FakeAgents
from factory.contracts import (
    AuditReport,
    BlockedTicket,
    Finding,
    Implementation,
    Plan,
    Review,
    Ticket,
)

TICKET = Ticket(
    id="T1",
    goal="Greet the user",
    criteria=["The app prints hello"],
    depends_on=[],
)

REVIEW = Review(
    ticket_id="T1",
    target="fake-commit-T1",
    verdict="changes",
    findings=[
        Finding(
            severity="blocking",
            where="app.py:3",
            problem="The app crashes without a name",
            reproduce="Run the app with an empty name",
        )
    ],
    evidence=[],
)


PLAN = Plan(ticket_id="T1", changes=["Greet"], tests=["Prints hello"], risks=[])


IMPLEMENTATION = Implementation(ticket_id="T1", commit="74ea802")


async def test_write_plan_is_for_the_given_ticket():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET)

    assert plan.ticket_id == "T1"


async def test_write_code_returns_a_commit_for_the_ticket():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET)
    implementation = await agents.write_code(plan)

    assert implementation.ticket_id == "T1"
    assert implementation.commit == "fake-commit-T1"


async def test_review_plan_agrees_with_the_given_version():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET)
    review = await agents.review_plan(plan, target="T1-plan-1")

    assert review.verdict == "agreed"
    assert review.target == "T1-plan-1"


async def test_review_code_agrees_with_the_given_commit():
    agents = FakeAgents()
    implementation = Implementation(ticket_id="T1", commit="74ea802")
    review = await agents.review_code(implementation)

    assert review.verdict == "agreed"
    assert review.target == "74ea802"


async def test_create_ticket_returns_two_dependent_tickets():
    agents = FakeAgents()
    ticket_list = await agents.create_tickets("Build a greeter", profile=None)

    assert [ticket.id for ticket in ticket_list.items] == ["T1", "T2"]
    assert ticket_list.items[1].depends_on == ["T1"]


async def test_resolve_dispute_sides_with_the_author():
    agents = FakeAgents()
    implementation = Implementation(ticket_id="T1", commit="74ea802")

    review = await agents.review_code(implementation)
    decision = await agents.resolve_dispute(review)

    assert decision.ticket_id == "T1"
    assert decision.decision == "author"


async def test_write_report_is_done_without_blocked_tickets():
    agents = FakeAgents()
    report = await agents.write_report(blocked_tickets=[])

    assert report.status == "done"


async def test_write_report_is_blocked_with_blocked_tickets():
    agents = FakeAgents()
    blocked = BlockedTicket(ticket_id="T2", reason="No API key")
    report = await agents.write_report(blocked_tickets=[blocked])

    assert report.status == "blocked"
    assert report.blocked_tickets == [blocked]


async def test_analyze_project_describes_the_given_repo():
    agents = FakeAgents()
    profile = await agents.analyze_project("/projects/greeter")

    assert profile.purpose[0].confidence == "confirmed"
    assert profile.purpose[0].evidence == ["/projects/greeter/README.md"]
    assert profile.test_command is None


async def test_audit_project_finds_no_problems():
    agents = FakeAgents()
    audit = await agents.audit_project(commit="74ea802")

    assert audit.findings == []
    assert audit.evidence == ["fake-audit-74ea802"]


async def test_write_plan_includes_the_review_findings():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET, review=REVIEW)

    assert plan.changes == ["Greet the user", "The app crashes without a name"]


async def test_write_code_makes_a_new_commit_after_a_review():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET)
    implementation = await agents.write_code(plan, review=REVIEW)

    assert implementation.commit == "fake-commit-T1-fix"


async def test_review_code_follows_the_scripted_verdicts():
    agents = FakeAgents(code_verdicts=["changes"])
    implementation = Implementation(ticket_id="T1", commit="74ea802")

    first = await agents.review_code(implementation)
    second = await agents.review_code(implementation)

    assert first.verdict == "changes"
    assert first.findings[0].severity == "blocking"
    assert second.verdict == "agreed"
    assert second.findings == []


async def test_review_plan_has_its_own_verdicts():
    agents = FakeAgents(plan_verdicts=["blocked"])
    plan = await agents.write_plan(TICKET)
    implementation = await agents.write_code(plan)

    plan_review = await agents.review_plan(plan, target="T1-plan-1")
    code_review = await agents.review_code(implementation)

    assert plan_review.verdict == "blocked"
    assert code_review.verdict == "agreed"


async def test_resolve_dispute_follows_the_scripted_decisions():
    agents = FakeAgents(decisions=["blocked"])

    first = await agents.resolve_dispute(REVIEW)
    second = await agents.resolve_dispute(REVIEW)

    assert first.decision == "blocked"
    assert second.decision == "author"


async def test_audit_project_reports_each_scripted_finding_once():
    finding = REVIEW.findings[0]
    agents = FakeAgents(audit_findings=[finding])

    first = await agents.audit_project(commit="74ea802")
    second = await agents.audit_project(commit="74ea802-fix")

    assert first.findings == [finding]
    assert second.findings == []


async def test_create_tickets_returns_the_scripted_tickets():
    agents = FakeAgents(tickets=[TICKET])
    ticket_list = await agents.create_tickets("Build a greeter", profile=None)

    assert ticket_list.items == [TICKET]


async def test_create_tickets_makes_a_fix_ticket_for_the_audit():
    agents = FakeAgents()
    audit = AuditReport(findings=REVIEW.findings, evidence=[])
    ticket_list = await agents.create_tickets("Greet", profile=None, audit=audit)

    assert [ticket.id for ticket in ticket_list.items] == ["F1"]
    assert ticket_list.items[0].goal == "The app crashes without a name"


@pytest.mark.parametrize(
    "step, inputs",
    [
        ("analyze_project", ["/projects/greeter"]),
        ("create_tickets", ["Greet", None]),
        ("write_plan", [TICKET]),
        ("review_plan", [PLAN, "T1-plan-1"]),
        ("write_code", [PLAN]),
        ("review_code", [IMPLEMENTATION]),
        ("resolve_dispute", [REVIEW]),
        ("audit_project", ["74ea802"]),
        ("write_report", [[]]),
    ],
)
async def test_every_agent_can_fail_once(step, inputs):
    agents = FakeAgents(failures={step: ["network"]})
    call_agent = getattr(agents, step)

    with pytest.raises(ConnectionError):
        await call_agent(*inputs)

    assert await call_agent(*inputs) == await getattr(FakeAgents(), step)(*inputs)


async def test_agent_can_be_silent():
    agents = FakeAgents(failures={"write_code": ["slow"]})

    with pytest.raises(TimeoutError):
        await asyncio.wait_for(agents.write_code(PLAN), timeout=0.05)


async def test_agent_can_return_a_wrong_answer():
    agents = FakeAgents(failures={"write_code": ["wrong_answer"]})

    with pytest.raises(ValidationError):
        await agents.write_code(PLAN)


async def test_misspelled_failure_is_an_error():
    agents = FakeAgents(failures={"write_code": ["netwrok"]})

    with pytest.raises(ValueError, match="netwrok"):
        await agents.write_code(PLAN)


async def test_failed_review_keeps_its_scripted_verdict():
    agents = FakeAgents(
        code_verdicts=["changes"], failures={"review_code": ["network"]}
    )

    with pytest.raises(ConnectionError):
        await agents.review_code(IMPLEMENTATION)

    review = await agents.review_code(IMPLEMENTATION)

    assert review.verdict == "changes"


async def test_agent_can_fail_on_the_second_call():
    agents = FakeAgents(failures={"write_code": ["ok", "network"]})

    implementation = await agents.write_code(PLAN)
    assert implementation.ticket_id == "T1"

    with pytest.raises(ConnectionError):
        await agents.write_code(PLAN)
