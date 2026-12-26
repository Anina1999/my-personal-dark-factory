from factory.agents.fake import FakeAgents
from factory.graph import build_graph

TICKET_STEPS = ["write_plan", "review_plan", "write_code", "review_code", "merge"]


async def run_steps(agents, **extra):
    graph = build_graph(agents)
    steps = []

    async for update in graph.astream(
        {"task": "Greet", **extra}, stream_mode="updates"
    ):
        steps += update

    return steps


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
