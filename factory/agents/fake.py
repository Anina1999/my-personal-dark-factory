from factory.contracts import Implementation, Plan, Review, Ticket


class FakeAgents:
    async def write_plan(self, ticket: Ticket) -> Plan:
        return Plan(
            ticket_id=ticket.id,
            changes=[ticket.goal],
            tests=ticket.criteria,
            risks=[],
        )

    async def write_code(self, plan: Plan) -> Implementation:
        return Implementation(
            ticket_id=plan.ticket_id,
            commit=f"fake-commit-{plan.ticket_id}",
        )

    async def review_plan(self, plan: Plan, target: str) -> Review:
        return Review(
            ticket_id=plan.ticket_id,
            target=target,
            verdict="agreed",
            findings=[],
            evidence=[],
        )

    async def review_code(self, implementation: Implementation) -> Review:
        return Review(
            ticket_id=implementation.ticket_id,
            target=implementation.commit,
            verdict="agreed",
            findings=[],
            evidence=[],
        )
