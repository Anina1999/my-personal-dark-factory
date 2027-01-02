from typing import TypedDict

from factory.agents.fake import FakeAgents
from factory.contracts import (
    AuditReport,
    BlockedTicket,
    FailedAttempt,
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


class State(TypedDict, total=False):
    audit: AuditReport
    audit_count: int
    task: str
    tickets: list[Ticket]
    current: int
    plan: Plan
    plan_review: Review | None
    plan_review_count: int
    plan_decision: ManagerDecision | None
    blocked: list[BlockedTicket]
    profile: ProjectProfile
    failure: str | None
    implementation: Implementation
    code_review: Review | None
    code_review_count: int
    code_decision: ManagerDecision | None
    merged: list[str]
    report: Report
    repo_path: str
    rejected: list[RejectedReview]


FRESH_TICKET = {
    "plan_review": None,
    "plan_review_count": 0,
    "plan_decision": None,
    "code_review": None,
    "code_review_count": 0,
    "code_decision": None,
    "failure": None,
}


def block_reason(state: State) -> str:
    ticket = state["tickets"][state["current"]]
    blocked_ids = [blocked.ticket_id for blocked in state["blocked"]]

    for needed in ticket.depends_on:
        if needed in blocked_ids:
            return f"Needs {needed}, which is blocked"

    if state.get("failure"):
        return state["failure"]

    decision = state.get("code_decision") or state["plan_decision"]

    if decision.decision == "blocked":
        return decision.reason

    review = state.get("code_review") or state["plan_review"]
    problems = "; ".join(finding.problem for finding in review.findings)

    return f"Not agreed after the last try: {problems}"


def add_rejected(
    state: State, review: Review, decision: ManagerDecision
) -> list[RejectedReview]:
    rejected = state.get("rejected", [])

    if decision.decision != "author":
        return rejected

    return [*rejected, RejectedReview(review=review, reason=decision.reason)]


class Nodes:
    def __init__(self, agents: FakeAgents):
        self.agents = agents
        self.failed_attempts: list[FailedAttempt] = []

    async def analyze_project(self, state: State) -> State:
        repo_path = state["repo_path"]
        profile = await self.agents.analyze_project(repo_path)

        return {"profile": profile}

    async def create_tickets(self, state: State) -> State:
        ticket_list = await self.agents.create_tickets(
            state["task"], profile=state.get("profile")
        )

        return {"tickets": ticket_list.items, "merged": [], "current": 0, "blocked": []}

    async def write_plan(self, state: State) -> State:
        ticket = state["tickets"][state["current"]]
        review = state.get("plan_review")
        plan = await self.agents.write_plan(ticket, review=review)

        return {"plan": plan}

    async def review_plan(self, state: State) -> State:
        plan = state["plan"]
        count = state.get("plan_review_count", 0) + 1
        target = f"{plan.ticket_id}-plan-{count}"
        review = await self.agents.review_plan(plan, target=target)

        return {"plan_review": review, "plan_review_count": count}

    async def write_code(self, state: State) -> State:
        plan = state["plan"]
        review = state.get("code_review")
        implementation = await self.agents.write_code(plan, review=review)

        return {"implementation": implementation}

    async def review_code(self, state: State) -> State:
        count = state.get("code_review_count", 0) + 1
        implementation = state["implementation"]
        review = await self.agents.review_code(implementation)

        return {"code_review": review, "code_review_count": count}

    async def create_fix_tickets(self, state: State) -> State:
        fixes = await self.agents.create_tickets(
            state["task"], profile=state.get("profile"), audit=state["audit"]
        )
        all_tickets = TicketList(
            items=[*state["tickets"], *fixes.items], assumptions=[]
        )

        return {"tickets": all_tickets.items}

    async def merge(self, state: State) -> State:
        implementation = state["implementation"]
        review = state["code_review"]
        decision = state.get("code_decision")

        if review.target != implementation.commit:
            raise ValueError("the review is for another commit")

        manager_approved = decision and decision.decision == "author"

        if review.verdict != "agreed" and not manager_approved:
            raise ValueError("the code is not approved")

        return {
            "merged": [*state["merged"], implementation.commit],
            "current": state["current"] + 1,
            **FRESH_TICKET,
        }

    async def resolve_plan_dispute(self, state: State) -> State:
        plan_review = state["plan_review"]
        plan_decision = await self.agents.resolve_dispute(plan_review)

        return {
            "plan_decision": plan_decision,
            "rejected": add_rejected(state, plan_review, plan_decision),
        }

    async def resolve_code_dispute(self, state: State) -> State:
        code_review = state["code_review"]
        code_decision = await self.agents.resolve_dispute(code_review)

        return {
            "code_decision": code_decision,
            "rejected": add_rejected(state, code_review, code_decision),
        }

    async def block_ticket(self, state: State) -> State:
        ticket = state["tickets"][state["current"]]
        blocked = BlockedTicket(ticket_id=ticket.id, reason=block_reason(state))

        return {
            "blocked": [*state["blocked"], blocked],
            "current": state["current"] + 1,
            **FRESH_TICKET,
        }

    async def audit_project(self, state: State) -> State:
        commit = state["merged"][-1]
        count = state.get("audit_count", 0) + 1
        audit = await self.agents.audit_project(commit)

        return {"audit": audit, "audit_count": count}

    async def write_report(self, state: State) -> State:
        blocked = state.get("blocked", [])
        rejected = state.get("rejected", [])
        report = await self.agents.write_report(
            blocked_tickets=blocked,
            rejected_reviews=rejected,
            audit=state.get("audit"),
            failed_attempts=self.failed_attempts,
        )

        return {"report": report}

    async def write_emergency_report(self, state: State) -> State:
        blocked = state.get("blocked", [])
        audit = state.get("audit")
        findings = audit.findings if audit else []
        open_findings = [item for item in findings if item.severity == "blocking"]
        suggestions = [item.problem for item in findings if item.severity == "minor"]
        finished = audit and not blocked and not open_findings

        report = Report(
            status="done" if finished else "blocked",
            summary=f"Written by the program. {state['failure']}",
            blocked_tickets=blocked,
            rejected_reviews=state.get("rejected", []),
            open_findings=open_findings,
            suggestions=suggestions,
            failed_attempts=self.failed_attempts,
        )

        return {"report": report}
