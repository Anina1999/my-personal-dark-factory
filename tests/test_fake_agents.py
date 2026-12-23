from factory.agents.fake import FakeAgents
from factory.contracts import Ticket

TICKET = Ticket(
    id="T1",
    goal="Greet the user",
    criteria=["The app prints hello"],
    depends_on=[],
)


async def test_write_plan_is_for_the_given_ticket():
    agents = FakeAgents()
    plan = await agents.write_plan(TICKET)

    assert plan.ticket_id == "T1"
