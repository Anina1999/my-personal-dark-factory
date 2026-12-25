from factory.contracts import (
    AuditReport,
    Claim,
    Finding,
    Implementation,
    ManagerDecision,
    Plan,
    ProjectProfile,
    Report,
    Review,
    Ticket,
    TicketList,
)

FINDING = Finding(
    severity="blocking",
    where="app.py:3",
    problem="The app crashes without a name",
    reproduce="Run the app with an empty name",
)


class FakeAgents:
    def __init__(
        self,
        plan_verdicts: list[str] | None = None,
        code_verdicts: list[str] | None = None,
    ):
        self.plan_verdicts = list(plan_verdicts or [])
        self.code_verdicts = list(code_verdicts or [])

    async def write_plan(self, ticket: Ticket, review: Review | None = None) -> Plan:
        changes = [ticket.goal]

        if review:
            changes += [finding.problem for finding in review.findings]

        return Plan(
            ticket_id=ticket.id,
            changes=changes,
            tests=ticket.criteria,
            risks=[],
        )

    async def write_code(
        self, plan: Plan, review: Review | None = None
    ) -> Implementation:
        commit = f"fake-commit-{plan.ticket_id}"

        if review:
            commit = f"{review.target}-fix"

        return Implementation(
            ticket_id=plan.ticket_id,
            commit=commit,
        )

    async def review_plan(self, plan: Plan, target: str) -> Review:
        return self._review(plan.ticket_id, target, self.plan_verdicts)

    async def review_code(self, implementation: Implementation) -> Review:
        return self._review(
            implementation.ticket_id, implementation.commit, self.code_verdicts
        )

    def _review(self, ticket_id: str, target: str, verdicts: list[str]) -> Review:
        verdict = verdicts.pop(0) if verdicts else "agreed"

        return Review(
            ticket_id=ticket_id,
            target=target,
            verdict=verdict,
            findings=[] if verdict == "agreed" else [FINDING],
            evidence=[],
        )

    async def create_tickets(
        self, task: str, profile: ProjectProfile | None
    ) -> TicketList:
        first = Ticket(
            id="T1",
            goal=task,
            criteria=["The app works"],
            depends_on=[],
        )

        second = Ticket(
            id="T2",
            goal="Write the README",
            criteria=["The README explains how to run the app"],
            depends_on=["T1"],
        )

        return TicketList(items=[first, second], assumptions=[])

    async def resolve_dispute(self, review: Review) -> ManagerDecision:
        return ManagerDecision(
            ticket_id=review.ticket_id,
            decision="author",
            reason="The fake manager always sides with the author",
        )

    async def write_report(self, blocked_tickets: list[str]) -> Report:
        return Report(
            status="blocked" if blocked_tickets else "done",
            summary="Fake run finished",
            blocked_tickets=blocked_tickets,
            suggestions=[],
        )

    async def analyze_project(self, repo_path: str) -> ProjectProfile:
        purpose = Claim(
            text="The app greets the user",
            evidence=[f"{repo_path}/README.md"],
            confidence="confirmed",
        )

        return ProjectProfile(
            purpose=[purpose],
            structure=[],
            conventions=[],
            working=[],
            unfinished=[],
            risks=[],
            build_command=None,
            test_command=None,
            baseline_commit="fake-baseline",
            assumptions=[],
        )

    async def audit_project(self, commit: str) -> AuditReport:
        return AuditReport(findings=[], evidence=[f"fake-audit-{commit}"])
