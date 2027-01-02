import asyncio

import pytest

from factory.agents.fake import FINDING, FakeAgents
from factory.contracts import Ticket
from factory.graph import build_graph
from factory.limits import Limits

TICKET_STEPS = ["write_plan", "review_plan", "write_code", "review_code", "merge"]

INDEPENDENT_TICKETS = [
    Ticket(id="T1", goal="Greet", criteria=["OK"], depends_on=[]),
    Ticket(id="T2", goal="Write the README", criteria=["OK"], depends_on=[]),
]


async def run_steps(agents, **extra):
    graph = build_graph(agents)
    steps = []

    async for update in graph.astream(
        {"task": "Greet", **extra}, stream_mode="updates"
    ):
        steps += update

    return steps


def blocked_reasons(result):
    return {
        ticket.ticket_id: ticket.reason for ticket in result["report"].blocked_tickets
    }


async def test_graph_repeats_the_steps_from_every_ticket():
    steps = await run_steps(FakeAgents())

    assert steps == [
        "create_tickets",
        *TICKET_STEPS,
        *TICKET_STEPS,
        "audit_project",
        "write_report",
    ]


async def test_graph_merges_every_ticket_and_reports_done():
    graph = build_graph(FakeAgents())
    result = await graph.ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1", "fake-commit-T2"]
    assert result["report"].status == "done"


async def test_graph_analyzes_an_existing_project_first():
    steps = await run_steps(FakeAgents(), repo_path="./my-project")

    assert steps[:2] == ["analyze_project", "create_tickets"]


async def test_graph_returns_the_plan_for_changes():
    steps = await run_steps(FakeAgents(plan_verdicts=["changes"]))

    assert steps[:6] == [
        "create_tickets",
        "write_plan",
        "review_plan",
        "write_plan",
        "review_plan",
        "write_code",
    ]


async def test_graph_returns_the_plan_at_most_twice():
    steps = await run_steps(FakeAgents(plan_verdicts=["changes", "changes", "changes"]))

    first_ticket = steps[: steps.index("merge")]

    assert first_ticket.count("write_plan") == 3
    assert first_ticket.count("review_plan") == 3


async def test_graph_returns_the_code_at_most_twice():
    steps = await run_steps(FakeAgents(code_verdicts=["changes", "changes", "changes"]))
    first_ticket = steps[: steps.index("merge")]

    assert first_ticket.count("write_plan") == 1
    assert first_ticket.count("write_code") == 3
    assert first_ticket.count("review_code") == 3


async def test_graph_merges_the_fixed_commit():
    graph = build_graph(FakeAgents(code_verdicts=["changes"]))
    result = await graph.ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1-fix", "fake-commit-T2"]


async def test_manager_sides_with_the_plan_author():
    steps = await run_steps(FakeAgents(plan_verdicts=["changes"] * 3))
    dispute = steps.index("resolve_plan_dispute")

    assert steps[:dispute].count("review_plan") == 3
    assert steps[dispute + 1] == "write_code"


async def test_manager_gives_the_plan_one_last_try():
    agents = FakeAgents(plan_verdicts=["changes"] * 3, decisions=["reviewer"])
    steps = await run_steps(agents)
    dispute = steps.index("resolve_plan_dispute")

    assert steps[dispute + 1 : dispute + 4] == [
        "write_plan",
        "review_plan",
        "write_code",
    ]


async def test_failed_last_try_blocks_the_ticket():
    agents = FakeAgents(
        plan_verdicts=["changes"] * 4,
        decisions=["reviewer"],
        tickets=INDEPENDENT_TICKETS,
    )
    steps = await run_steps(agents)

    assert steps.count("resolve_plan_dispute") == 1
    assert steps.count("block_ticket") == 1


async def test_blocked_plan_does_not_stop_the_next_ticket():
    agents = FakeAgents(
        plan_verdicts=["blocked"],
        decisions=["blocked"],
        tickets=INDEPENDENT_TICKETS,
    )
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T2"]
    assert blocked_reasons(result) == {"T1": "Fake decision"}


async def test_manager_sides_with_the_code_author():
    steps = await run_steps(FakeAgents(code_verdicts=["changes"] * 3))
    dispute = steps.index("resolve_code_dispute")

    assert steps[:dispute].count("review_code") == 3
    assert steps[dispute + 1] == "merge"


async def test_failed_last_try_blocks_the_code():
    agents = FakeAgents(
        code_verdicts=["changes"] * 4,
        decisions=["reviewer"],
        tickets=INDEPENDENT_TICKETS,
    )
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T2"]
    assert blocked_reasons(result) == {
        "T1": "Not agreed after the last try: The app crashes without a name"
    }


async def test_plan_dispute_does_not_count_for_the_code():
    agents = FakeAgents(plan_verdicts=["blocked"], code_verdicts=["changes"])
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1-fix", "fake-commit-T2"]


async def test_blocked_ticket_blocks_the_ones_that_need_it():
    agents = FakeAgents(plan_verdicts=["blocked"], decisions=["blocked"])
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == []
    assert blocked_reasons(result) == {
        "T1": "Fake decision",
        "T2": "Needs T1, which is blocked",
    }


async def test_nothing_merged_skips_the_audit():
    agents = FakeAgents(plan_verdicts=["blocked"], decisions=["blocked"])
    steps = await run_steps(agents)

    assert steps[-3:] == ["block_ticket", "block_ticket", "write_report"]


async def test_report_shows_the_rejected_reviews():
    agents = FakeAgents(plan_verdicts=["changes"] * 3, code_verdicts=["changes"] * 3)
    result = await build_graph(agents).ainvoke({"task": "Greet"})
    rejected = result["report"].rejected_reviews

    assert [item.review.target for item in rejected] == [
        "T1-plan-3",
        "fake-commit-T1-fix-fix",
    ]


async def test_audit_returns_the_work_once():
    agents = FakeAgents(audit_findings=[FINDING])
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1", "fake-commit-T2", "fake-commit-F1"]
    assert result["audit_count"] == 2


async def test_second_audit_never_returns_the_work():
    steps = await run_steps(FakeAgents(audit_findings=[FINDING, FINDING]))

    assert steps.count("create_fix_tickets") == 1
    assert steps[-2:] == ["audit_project", "write_report"]


async def test_minor_audit_finding_does_not_return_the_work():
    minor = FINDING.model_copy(update={"severity": "minor"})
    steps = await run_steps(FakeAgents(audit_findings=[minor]))

    assert "create_fix_tickets" not in steps


async def test_report_is_blocked_when_the_second_audit_finds_a_problem():
    agents = FakeAgents(audit_findings=[FINDING, FINDING])
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["report"].status == "blocked"
    assert result["report"].open_findings == [FINDING]


async def test_minor_audit_finding_becomes_a_suggestion():
    minor = FINDING.model_copy(update={"severity": "minor"})
    agents = FakeAgents(audit_findings=[minor])
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["report"].status == "done"
    assert result["report"].suggestions == ["The app crashes without a name"]


AGENT_STEPS = [
    "analyze_project",
    "create_tickets",
    "write_plan",
    "review_plan",
    "write_code",
    "review_code",
    "resolve_dispute",
    "audit_project",
    "write_report",
]


async def run_with_failures(limits, failures):
    agents = FakeAgents(code_verdicts=["blocked"], failures=failures)
    graph = build_graph(agents, limits)

    async with asyncio.timeout(3):
        return await graph.ainvoke({"task": "Greet", "repo_path": "./my-project"})


@pytest.mark.parametrize("step", AGENT_STEPS)
async def test_every_agent_survives_three_network_errors(step):
    limits = Limits(network_pause=0.01)
    result = await run_with_failures(limits, {step: ["network"] * 3})

    assert result["report"].status == "done"


SHORT = Limits(
    code_timeout=0.6, agent_timeout=0.3, timeout_attempts=1, network_pause=0.01
)


@pytest.mark.parametrize(
    "step, status",
    [
        ("analyze_project", "blocked"),
        ("create_tickets", "blocked"),
        ("audit_project", "blocked"),
        ("write_report", "done"),
    ],
)
async def test_silent_agent_outside_a_ticket_ends_with_a_report(step, status):
    result = await run_with_failures(SHORT, {step: ["slow"]})

    assert result["report"].status == status
    assert result["report"].summary == (
        f"Written by the program. {step} failed: no answer in 0.005 minutes"
    )


@pytest.mark.parametrize(
    "step, minutes",
    [
        ("write_plan", "0.005"),
        ("review_plan", "0.005"),
        ("write_code", "0.01"),
        ("review_code", "0.005"),
    ],
)
async def test_silent_agent_blocks_the_ticket(step, minutes):
    result = await run_with_failures(SHORT, {step: ["slow"]})

    assert blocked_reasons(result) == {
        "T1": f"{step} failed: no answer in {minutes} minutes",
        "T2": "Needs T1, which is blocked",
    }


async def test_graph_has_limits_by_default():
    graph = build_graph(FakeAgents())

    assert graph.nodes["write_code"].timeout.run_timeout == 1800
    assert graph.nodes["review_code"].timeout.run_timeout == 900


async def test_manager_blocks_the_code():
    agents = FakeAgents(
        code_verdicts=["blocked"],
        decisions=["blocked"],
        tickets=INDEPENDENT_TICKETS,
    )
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T2"]
    assert blocked_reasons(result) == {"T1": "Fake decision"}
    assert result["report"].rejected_reviews == []


async def test_blocked_code_does_not_use_the_old_plan_decision():
    agents = FakeAgents(
        plan_verdicts=["blocked"],
        code_verdicts=["blocked"],
        decisions=["author", "blocked"],
        tickets=INDEPENDENT_TICKETS,
    )
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert blocked_reasons(result) == {"T1": "Fake decision"}


async def test_only_tickets_that_need_the_blocked_one_are_blocked():
    tickets = [
        *INDEPENDENT_TICKETS,
        Ticket(id="T3", goal="Test", criteria=["OK"], depends_on=["T1", "T2"]),
        Ticket(id="T4", goal="Style", criteria=["OK"], depends_on=["T1"]),
    ]
    agents = FakeAgents(
        plan_verdicts=["agreed", "blocked"], decisions=["blocked"], tickets=tickets
    )
    result = await build_graph(agents).ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1", "fake-commit-T4"]
    assert blocked_reasons(result) == {
        "T2": "Fake decision",
        "T3": "Needs T2, which is blocked",
    }


@pytest.mark.parametrize(
    "verdicts, step",
    [
        ({"plan_verdicts": ["blocked"]}, "resolve_plan_dispute"),
        ({"code_verdicts": ["blocked"]}, "resolve_code_dispute"),
    ],
)
async def test_failed_manager_blocks_the_ticket(verdicts, step):
    agents = FakeAgents(**verdicts, failures={"resolve_dispute": ["network"] * 4})
    result = await build_graph(agents, SHORT).ainvoke({"task": "Greet"})

    assert blocked_reasons(result)["T1"] == f"{step} failed: network error"


async def test_failed_ticket_does_not_stop_the_next_one():
    agents = FakeAgents(
        tickets=INDEPENDENT_TICKETS, failures={"write_code": ["network"] * 4}
    )
    result = await build_graph(agents, SHORT).ainvoke({"task": "Greet"})

    assert blocked_reasons(result) == {"T1": "write_code failed: network error"}
    assert result["merged"] == ["fake-commit-T2"]


async def test_our_own_bug_is_not_a_blocked_ticket():
    agents = FakeAgents(failures={"write_code": ["our_bug"]})

    with pytest.raises(ValueError, match="our_bug"):
        await build_graph(agents, SHORT).ainvoke({"task": "Greet"})


async def test_failed_fix_tickets_end_with_a_report():
    agents = FakeAgents(
        audit_findings=[FINDING],
        failures={"create_tickets": ["ok", *["network"] * 4]},
    )
    result = await build_graph(agents, SHORT).ainvoke({"task": "Greet"})

    assert result["report"].status == "blocked"
    assert result["report"].open_findings == [FINDING]
    assert "create_fix_tickets failed: network error" in result["report"].summary
