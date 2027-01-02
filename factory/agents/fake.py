import asyncio

from factory.contracts import (
    AuditReport,
    BlockedTicket,
    Claim,
    FailedAttempt,
    Finding,
    Implementation,
    ManagerDecision,
    Plan,
    ProjectProfile,
    RejectedReview,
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
        decisions: list[str] | None = None,
        audit_findings: list[Finding] | None = None,
        tickets: list[Ticket] | None = None,
        failures: dict[str, list[str]] | None = None,
    ):
        self.plan_verdicts = list(plan_verdicts or [])
        self.code_verdicts = list(code_verdicts or [])
        self.decisions = list(decisions or [])
        self.audit_findings = list(audit_findings or [])
        self.tickets = list(tickets or [])
        self.failures = {step: list(items) for step, items in (failures or {}).items()}

    async def _fail(self, step: str) -> None:
        failures = self.failures.get(step, [])

        if not failures:
            return

        failure = failures.pop(0)

        if failure == "ok":
            return

        if failure == "network":
            raise ConnectionError("Fake network error")

        if failure == "slow":
            await asyncio.sleep(3600)

        if failure == "wrong_answer":
            Implementation.model_validate({})

        raise ValueError(f"Unknown failure: {failure}")

    async def write_plan(self, ticket: Ticket, review: Review | None = None) -> Plan:
        await self._fail("write_plan")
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
        await self._fail("write_code")
        commit = f"fake-commit-{plan.ticket_id}"

        if review:
            commit = f"{review.target}-fix"

        return Implementation(
            ticket_id=plan.ticket_id,
            commit=commit,
        )

    async def review_plan(self, plan: Plan, target: str) -> Review:
        await self._fail("review_plan")

        return self._review(plan.ticket_id, target, self.plan_verdicts)

    async def review_code(self, implementation: Implementation) -> Review:
        await self._fail("review_code")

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
        self,
        task: str,
        profile: ProjectProfile | None,
        audit: AuditReport | None = None,
    ) -> TicketList:

        await self._fail("create_tickets")

        if audit:
            fix = Ticket(
                id="F1",
                goal=audit.findings[0].problem,
                criteria=[audit.findings[0].reproduce],
                depends_on=[],
            )

            return TicketList(items=[fix], assumptions=[])

        if self.tickets:
            return TicketList(items=self.tickets, assumptions=[])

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
        await self._fail("resolve_dispute")
        decision = self.decisions.pop(0) if self.decisions else "author"
        return ManagerDecision(
            ticket_id=review.ticket_id,
            decision=decision,
            reason="Fake decision",
        )

    async def write_report(
        self,
        blocked_tickets: list[BlockedTicket],
        rejected_reviews: list[RejectedReview] | None = None,
        audit: AuditReport | None = None,
        failed_attempts: list[FailedAttempt] | None = None,
    ) -> Report:
        await self._fail("write_report")
        findings = audit.findings if audit else []
        blocking = [item for item in findings if item.severity == "blocking"]
        minor = [item.problem for item in findings if item.severity == "minor"]

        return Report(
            status="blocked" if blocked_tickets or blocking else "done",
            summary="Fake run finished",
            blocked_tickets=blocked_tickets,
            rejected_reviews=rejected_reviews or [],
            open_findings=blocking,
            suggestions=minor,
            failed_attempts=failed_attempts or [],
        )

    async def analyze_project(self, repo_path: str) -> ProjectProfile:
        await self._fail("analyze_project")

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
        await self._fail("audit_project")
        findings = [self.audit_findings.pop(0)] if self.audit_findings else []

        return AuditReport(findings=findings, evidence=[f"fake-audit-{commit}"])
