from factory.contracts import Plan, Ticket


class FakeAgents:
    async def write_plan(self, ticket: Ticket) -> Plan:
        return Plan(
            ticket_id=ticket.id,
            changes=[ticket.goal],
            tests=ticket.criteria,
            risks=[],
        )
