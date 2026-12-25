from factory.agents.fake import FakeAgents
from factory.graph import build_graph

TICKET_STEPS = ["write_plan", "review_plan", "write_code", "review_code", "merge"]


async def test_graph_repeats_the_steps_from_every_ticket():
    graph = build_graph(FakeAgents())
    steps = []

    async for update in graph.astream({"task": "Greet"}, stream_mode="updates"):
        steps += update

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
    graph = build_graph(FakeAgents())
    task = {"task": "Greet", "repo_path": "./my-project"}
    steps = []

    async for update in graph.astream(task, stream_mode="updates"):
        steps += update

    assert steps[:2] == ["analyze_project", "create_tickets"]
