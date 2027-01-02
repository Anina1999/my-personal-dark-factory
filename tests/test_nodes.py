import pytest

from factory.agents.fake import FakeAgents
from factory.contracts import (
    AuditReport,
    BlockedTicket,
    FailedAttempt,
    Finding,
    Implementation,
    ManagerDecision,
    Plan,
    RejectedReview,
    Review,
    Ticket,
)
from factory.nodes import Nodes

TICKET = Ticket(
    id="T1",
    goal="Greet the user",
    criteria=["The app prints hello"],
    depends_on=[],
)

PLAN = Plan(
    ticket_id="T1",
    changes=["Greet the user"],
    tests=["The app prints hello"],
    risks=[],
)

IMPLEMENTATION = Implementation(ticket_id="T1", commit="74ea802")

PLAN_REVIEW = Review(
    ticket_id="T1",
    target="T1-plan-1",
    verdict="changes",
    findings=[
        Finding(
            severity="blocking",
            where="changes",
            problem="No plan for an empty name",
            reproduce="Run the app with an empty name",
        )
    ],
    evidence=[],
)

CODE_REVIEW = Review(
    ticket_id="T1",
    target="74ea802",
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


AGREED_REVIEW = Review(
    ticket_id="T1",
    target="74ea802",
    verdict="agreed",
    findings=[],
    evidence=[],
)


async def test_create_tickets_saves_the_tickets():
    nodes = Nodes(FakeAgents())
    update = await nodes.create_tickets({"task": "Greet the user"})

    assert [ticket.id for ticket in update["tickets"]] == ["T1", "T2"]
    assert update["merged"] == []
    assert update["current"] == 0


async def test_write_plan_uses_the_current_ticket():
    second = Ticket(
        id="T2",
        goal="Write the README",
        criteria=["OK"],
        depends_on=[],
    )

    nodes = Nodes(FakeAgents())
    update = await nodes.write_plan(
        {
            "tickets": [TICKET, second],
            "current": 1,
        }
    )

    assert update["plan"].ticket_id == "T2"


async def test_review_plan_names_the_plan_version():
    nodes = Nodes(FakeAgents())
    update = await nodes.review_plan({"plan": PLAN})

    assert update["plan_review"].target == "T1-plan-1"


async def test_write_code_follows_the_plan():
    nodes = Nodes(FakeAgents())
    update = await nodes.write_code({"plan": PLAN})

    assert update["implementation"].commit == "fake-commit-T1"


async def test_review_code_checks_the_same_commit():
    nodes = Nodes(FakeAgents())
    update = await nodes.review_code({"implementation": IMPLEMENTATION})

    assert update["code_review"].target == "74ea802"


async def test_merge_adds_the_commit_to_the_merged_ones():
    nodes = Nodes(FakeAgents())

    state = {
        "implementation": IMPLEMENTATION,
        "code_review": AGREED_REVIEW,
        "merged": ["c7f6f9a"],
        "current": 0,
    }

    update = await nodes.merge(state)

    assert update == {
        "merged": ["c7f6f9a", "74ea802"],
        "current": 1,
        "plan_review": None,
        "plan_review_count": 0,
        "plan_decision": None,
        "code_review": None,
        "code_review_count": 0,
        "code_decision": None,
        "failure": None,
    }
    assert state["merged"] == ["c7f6f9a"]


async def test_write_report_finishes_as_done():
    nodes = Nodes(FakeAgents())
    update = await nodes.write_report({"merged": ["74ea802"]})

    assert update["report"].status == "done"


class RecordingAgents(FakeAgents):
    async def create_tickets(self, task, profile):
        self.received_profile = profile

        return await super().create_tickets(task, profile)


async def test_analyze_project_reads_the_given_repo():
    nodes = Nodes(FakeAgents())
    update = await nodes.analyze_project({"repo_path": "./my-project"})

    assert update["profile"].purpose[0].evidence == ["./my-project/README.md"]


async def test_create_tickets_gives_the_profile_to_the_manager():
    agents = RecordingAgents()
    nodes = Nodes(agents)
    profile = await agents.analyze_project("./my-project")

    await nodes.create_tickets({"task": "Greet", "profile": profile})

    assert agents.received_profile == profile


async def test_audit_project_checks_the_last_merged_commit():
    nodes = Nodes(FakeAgents())
    update = await nodes.audit_project({"merged": ["c7f6f9a", "74ea802"]})

    assert update["audit"].evidence == ["fake-audit-74ea802"]


async def test_write_plan_gets_the_review():
    nodes = Nodes(FakeAgents())
    update = await nodes.write_plan(
        {"tickets": [TICKET], "current": 0, "plan_review": PLAN_REVIEW}
    )

    assert update["plan"].changes == ["Greet the user", "No plan for an empty name"]


async def test_review_plan_counts_the_review():
    nodes = Nodes(FakeAgents())
    update = await nodes.review_plan({"plan": PLAN, "plan_review_count": 1})

    assert update["plan_review"].target == "T1-plan-2"
    assert update["plan_review_count"] == 2


async def test_write_code_gets_the_review():
    nodes = Nodes(FakeAgents())
    update = await nodes.write_code({"plan": PLAN, "code_review": CODE_REVIEW})

    assert update["implementation"].commit == "74ea802-fix"


async def test_review_code_counts_the_reviews():
    nodes = Nodes(FakeAgents())
    update = await nodes.review_code(
        {"implementation": IMPLEMENTATION, "code_review_count": 1}
    )

    assert update["code_review_count"] == 2


async def test_resolve_plan_dispute_saves_the_decision():
    nodes = Nodes(FakeAgents(decisions=["reviewer"]))
    update = await nodes.resolve_plan_dispute({"plan_review": PLAN_REVIEW})

    assert update["plan_decision"].decision == "reviewer"


async def test_block_ticket_moves_to_the_next_one():
    nodes = Nodes(FakeAgents())
    decision = ManagerDecision(ticket_id="T1", decision="blocked", reason="No API key")

    update = await nodes.block_ticket(
        {
            "tickets": [TICKET],
            "current": 0,
            "blocked": [],
            "plan_review_count": 3,
            "plan_decision": decision,
        }
    )

    assert update["blocked"] == [BlockedTicket(ticket_id="T1", reason="No API key")]
    assert update["current"] == 1
    assert update["plan_review_count"] == 0


async def test_write_report_names_the_blocked_tickets():
    nodes = Nodes(FakeAgents())
    blocked = BlockedTicket(ticket_id="T1", reason="No API key")
    update = await nodes.write_report(
        {
            "merged": ["74ea802"],
            "blocked": [blocked],
        }
    )

    assert update["report"].status == "blocked"
    assert update["report"].blocked_tickets == [blocked]


async def test_resolve_code_dispute_saves_the_decision():
    nodes = Nodes(FakeAgents(decisions=["reviewer"]))
    update = await nodes.resolve_code_dispute({"code_review": CODE_REVIEW})

    assert update["code_decision"].decision == "reviewer"


async def test_merge_rejects_a_review_for_another_commit():
    nodes = Nodes(FakeAgents())
    newer = Implementation(ticket_id="T1", commit="74ea802-fix")

    with pytest.raises(ValueError, match="another commit"):
        await nodes.merge(
            {
                "implementation": newer,
                "code_review": AGREED_REVIEW,
                "merged": [],
                "current": 0,
            }
        )


async def test_merge_rejects_code_without_approval():
    nodes = Nodes(FakeAgents())

    with pytest.raises(ValueError, match="not approved"):
        await nodes.merge(
            {
                "implementation": IMPLEMENTATION,
                "code_review": CODE_REVIEW,
                "merged": [],
                "current": 0,
            }
        )


async def test_merge_accepts_the_manager_decision_for_the_author():
    nodes = Nodes(FakeAgents())
    decision = ManagerDecision(ticket_id="T1", decision="author", reason="Works")

    update = await nodes.merge(
        {
            "implementation": IMPLEMENTATION,
            "code_review": CODE_REVIEW,
            "code_decision": decision,
            "merged": [],
            "current": 0,
        }
    )

    assert update["merged"] == ["74ea802"]


async def test_manager_decision_for_the_author_keeps_the_rejected_review():
    nodes = Nodes(FakeAgents(decisions=["author"]))
    update = await nodes.resolve_code_dispute(
        {"code_review": CODE_REVIEW, "rejected": []}
    )

    assert update["rejected"] == [
        RejectedReview(review=CODE_REVIEW, reason="Fake decision")
    ]


async def test_manager_decision_for_the_reviewer_rejects_nothing():
    nodes = Nodes(FakeAgents(decisions=["reviewer"]))
    update = await nodes.resolve_code_dispute(
        {"code_review": CODE_REVIEW, "rejected": []}
    )

    assert update["rejected"] == []


AUDIT = AuditReport(findings=CODE_REVIEW.findings, evidence=[])


async def test_audit_project_counts_the_audits():
    nodes = Nodes(FakeAgents())
    update = await nodes.audit_project({"merged": ["74ea802"], "audit_count": 1})

    assert update["audit_count"] == 2


async def test_create_fix_tickets_adds_them_after_the_old_ones():
    nodes = Nodes(FakeAgents())
    update = await nodes.create_fix_tickets(
        {"task": "Greet", "tickets": [TICKET], "audit": AUDIT}
    )

    assert [ticket.id for ticket in update["tickets"]] == ["T1", "F1"]


async def test_create_fix_tickets_rejects_a_repeated_id():
    nodes = Nodes(FakeAgents())
    old = Ticket(id="F1", goal="Greet", criteria=["OK"], depends_on=[])

    with pytest.raises(ValueError, match="F1 is repeated"):
        await nodes.create_fix_tickets(
            {"task": "Greet", "tickets": [old], "audit": AUDIT}
        )


@pytest.mark.parametrize("answer", ["reviewer", "blocked"])
async def test_merge_rejects_code_when_the_manager_is_not_for_the_author(answer):
    nodes = Nodes(FakeAgents())
    decision = ManagerDecision(ticket_id="T1", decision=answer, reason="Broken")

    with pytest.raises(ValueError, match="not approved"):
        await nodes.merge(
            {
                "implementation": IMPLEMENTATION,
                "code_review": CODE_REVIEW,
                "code_decision": decision,
                "merged": [],
                "current": 0,
            }
        )


async def test_merge_rejects_a_blocked_review():
    nodes = Nodes(FakeAgents())
    blocked = CODE_REVIEW.model_copy(update={"verdict": "blocked"})

    with pytest.raises(ValueError, match="not approved"):
        await nodes.merge(
            {
                "implementation": IMPLEMENTATION,
                "code_review": blocked,
                "merged": [],
                "current": 0,
            }
        )


async def test_block_ticket_names_every_problem():
    nodes = Nodes(FakeAgents())
    decision = ManagerDecision(ticket_id="T1", decision="reviewer", reason="Fix it")
    findings = [*PLAN_REVIEW.findings, *CODE_REVIEW.findings]
    review = CODE_REVIEW.model_copy(update={"findings": findings})

    update = await nodes.block_ticket(
        {
            "tickets": [TICKET],
            "current": 0,
            "blocked": [],
            "code_review": review,
            "code_decision": decision,
        }
    )

    assert update["blocked"][0].reason == (
        "Not agreed after the last try: "
        "No plan for an empty name; The app crashes without a name"
    )


async def test_create_tickets_gives_the_task_to_the_manager():
    nodes = Nodes(FakeAgents())
    update = await nodes.create_tickets({"task": "Greet the user"})

    assert update["tickets"][0].goal == "Greet the user"


class RecordingManager(FakeAgents):
    async def create_tickets(self, task, profile, audit=None):
        self.received = (task, profile, audit)

        return await super().create_tickets(task, profile, audit)

    async def resolve_dispute(self, review):
        self.received = review

        return await super().resolve_dispute(review)


async def test_create_fix_tickets_gives_everything_to_the_manager():
    agents = RecordingManager()
    profile = await agents.analyze_project("./my-project")

    await Nodes(agents).create_fix_tickets(
        {"task": "Greet", "profile": profile, "tickets": [TICKET], "audit": AUDIT}
    )

    assert agents.received == ("Greet", profile, AUDIT)


async def test_manager_gets_the_code_review_in_a_code_dispute():
    agents = RecordingManager()

    await Nodes(agents).resolve_code_dispute(
        {"plan_review": PLAN_REVIEW, "code_review": CODE_REVIEW}
    )

    assert agents.received == CODE_REVIEW


FAILURE = "write_report failed: network error"


async def write_emergency_report(**state):
    update = await Nodes(FakeAgents()).write_emergency_report(
        {"failure": FAILURE, **state}
    )

    return update["report"]


async def test_emergency_report_is_done_after_a_clean_audit():
    audit = AuditReport(findings=[], evidence=[])
    report = await write_emergency_report(audit=audit, blocked=[])

    assert report.status == "done"
    assert report.summary == f"Written by the program. {FAILURE}"


async def test_emergency_report_is_blocked_without_an_audit():
    report = await write_emergency_report(blocked=[])

    assert report.status == "blocked"


async def test_emergency_report_keeps_the_blocked_tickets_and_rejected_reviews():
    blocked = [BlockedTicket(ticket_id="T2", reason="No API key")]
    review = Review(
        ticket_id="T1", target="c1", verdict="blocked", findings=[], evidence=[]
    )
    rejected = [RejectedReview(review=review, reason="The author is right")]
    audit = AuditReport(findings=[], evidence=[])
    report = await write_emergency_report(
        audit=audit, blocked=blocked, rejected=rejected
    )

    assert report.status == "blocked"
    assert report.blocked_tickets == blocked
    assert report.rejected_reviews == rejected


async def test_emergency_report_separates_the_audit_findings():
    blocking = Finding(
        severity="blocking", where="a.py", problem="Crash", reproduce="Run it"
    )
    minor = blocking.model_copy(update={"severity": "minor", "problem": "Slow"})
    audit = AuditReport(findings=[blocking, minor], evidence=[])
    report = await write_emergency_report(audit=audit, blocked=[])

    assert report.status == "blocked"
    assert report.open_findings == [blocking]
    assert report.suggestions == ["Slow"]


@pytest.mark.parametrize("step", ["write_report", "write_emergency_report"])
async def test_both_reports_show_the_failed_attempts(step):
    nodes = Nodes(FakeAgents())
    attempt = FailedAttempt(step="review_code", reason="network error")
    nodes.failed_attempts.append(attempt)

    update = await getattr(nodes, step)({"failure": FAILURE})

    assert update["report"].failed_attempts == [attempt]
