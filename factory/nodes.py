from typing import TypedDict

from factory.agents.fake import FakeAgents
from factory.contracts import (
    AuditReport,
    Implementation,
    Plan,
    ProjectProfile,
    Report,
    Review,
    Ticket,
)


class State(TypedDict, total=False):
    audit: AuditReport
    task: str
    tickets: list[Ticket]
    current: int
    plan: Plan
    plan_review: Review | None
    plan_review_count: int
    profile: ProjectProfile
    implementation: Implementation
    code_review: Review | None
    code_review_count: int
    merged: list[str]
    report: Report
    repo_path: str


class Nodes:
    def __init__(self, agents: FakeAgents):
        self.agents = agents

    async def analyze_project(self, state: State) -> State:
        repo_path = state["repo_path"]
        profile = await self.agents.analyze_project(repo_path)

        return {"profile": profile}

    async def create_tickets(self, state: State) -> State:
        ticket_list = await self.agents.create_tickets(
            state["task"], profile=state.get("profile")
        )

        return {"tickets": ticket_list.items, "merged": [], "current": 0}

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

    async def merge(self, state: State) -> State:
        implementation = state["implementation"]

        return {
            "merged": [*state["merged"], implementation.commit],
            "current": state["current"] + 1,
            "plan_review": None,
            "plan_review_count": 0,
            "code_review": None,
            "code_review_count": 0,
        }

    async def audit_project(self, state: State) -> State:
        commit = state["merged"][-1]
        audit = await self.agents.audit_project(commit)

        return {"audit": audit}

    async def write_report(self, state: State) -> State:
        report = await self.agents.write_report(blocked_tickets=[])

        return {"report": report}
