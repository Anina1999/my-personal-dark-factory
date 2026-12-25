from factory.agents.fake import FakeAgents
from factory.graph import build_graph


async def test_graph_visits_the_steps_in_order():
    graph = build_graph(FakeAgents())
    steps = []

    async for update in graph.astream({"task": "Greet"}, stream_mode="updates"):
        steps += update

    assert steps == [
        "create_tickets",
        "write_plan",
        "review_plan",
        "write_code",
        "review_code",
        "merge",
        "write_report",
    ]


async def test_graph_merges_the_ticket_and_reports_done():
    graph = build_graph(FakeAgents())
    result = await graph.ainvoke({"task": "Greet"})

    assert result["merged"] == ["fake-commit-T1"]
    assert result["report"].status == "done"
