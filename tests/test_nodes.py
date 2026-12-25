from factory.agents.fake import FakeAgents
from factory.contracts import Implementation, Plan, Ticket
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


async def test_create_tickets_saves_the_tickets():
    nodes = Nodes(FakeAgents())
    update = await nodes.create_tickets({"task": "Greet the user"})

    assert [ticket.id for ticket in update["tickets"]] == ["T1", "T2"]
    assert update["merged"] == []
    assert update["current"] == 0


async def test_write_plan_uses_the_first_ticket():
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

    state = {"implementation": IMPLEMENTATION, "merged": ["c7f6f9a"], "current": 0}

    update = await nodes.merge(state)

    assert update == {"merged": ["c7f6f9a", "74ea802"], "current": 1}
    assert state["merged"] == ["c7f6f9a"]


async def test_write_report_finishes_as_done():
    nodes = Nodes(FakeAgents())
    update = await nodes.write_report({"merged": ["74ea802"]})

    assert update["report"].status == "done"
