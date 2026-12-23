from factory.agents.fake import FakeAgents
from factory.contracts import Implementation, Ticket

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
