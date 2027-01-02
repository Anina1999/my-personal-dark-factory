from typing import Literal

from langgraph.errors import NodeError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from factory.agents.fake import FakeAgents
from factory.limits import Limits, failure_text, retry_policies
from factory.nodes import Nodes, State

MAX_ROUNDS = 2
MAX_AUDIT_ROUNDS = 1


def after_start(state: State) -> str:
    if state.get("repo_path"):
        return "analyze_project"

    return "create_tickets"


def after_plan_review(state: State) -> str:
    verdict = state["plan_review"].verdict

    if verdict == "agreed":
        return "write_code"

    if state.get("plan_decision"):
        return "block_ticket"

    if verdict == "changes" and state["plan_review_count"] <= MAX_ROUNDS:
        return "write_plan"

    return "resolve_plan_dispute"


def after_plan_dispute(state: State) -> str:
    decision = state["plan_decision"].decision

    if decision == "author":
        return "write_code"

    if decision == "reviewer":
        return "write_plan"

    return "block_ticket"


def after_code_review(state: State) -> str:
    verdict = state["code_review"].verdict

    if verdict == "agreed":
        return "merge"

    if state.get("code_decision"):
        return "block_ticket"

    if verdict == "changes" and state["code_review_count"] <= MAX_ROUNDS:
        return "write_code"

    return "resolve_code_dispute"


def after_code_dispute(state: State) -> str:
    decision = state["code_decision"].decision

    if decision == "author":
        return "merge"

    if decision == "reviewer":
        return "write_code"

    return "block_ticket"


def after_ticket(state: State) -> str:
    if state["current"] < len(state["tickets"]):
        ticket = state["tickets"][state["current"]]
        blocked_ids = [blocked.ticket_id for blocked in state["blocked"]]

        if any(needed in blocked_ids for needed in ticket.depends_on):
            return "block_ticket"

        return "write_plan"

    if state["merged"]:
        return "audit_project"

    return "write_report"


def after_audit(state: State) -> str:
    has_blocking = any(
        finding.severity == "blocking" for finding in state["audit"].findings
    )

    if has_blocking and state["audit_count"] <= MAX_AUDIT_ROUNDS:
        return "create_fix_tickets"

    return "write_report"


async def block_failed_ticket(
    state: State, error: NodeError
) -> Command[Literal["block_ticket"]]:
    failure = f"{error.node} failed: {failure_text(error.error)}"

    return Command(update={"failure": failure}, goto="block_ticket")


async def stop_run(
    state: State, error: NodeError
) -> Command[Literal["write_emergency_report"]]:
    failure = f"{error.node} failed: {failure_text(error.error)}"

    return Command(update={"failure": failure}, goto="write_emergency_report")


def build_graph(agents: FakeAgents, limits: Limits | None = None):

    limits = limits or Limits()

    nodes = Nodes(agents)
    graph = StateGraph(State)

    graph.set_node_defaults(
        timeout=limits.agent_timeout, retry_policy=retry_policies(limits)
    )

    graph.add_node("analyze_project", nodes.analyze_project, error_handler=stop_run)
    graph.add_node("create_tickets", nodes.create_tickets, error_handler=stop_run)
    graph.add_node("write_plan", nodes.write_plan, error_handler=block_failed_ticket)
    graph.add_node("review_plan", nodes.review_plan, error_handler=block_failed_ticket)
    graph.add_node(
        "write_code",
        nodes.write_code,
        timeout=limits.code_timeout,
        error_handler=block_failed_ticket,
    )
    graph.add_node("review_code", nodes.review_code, error_handler=block_failed_ticket)
    graph.add_node("merge", nodes.merge)
    graph.add_node(
        "resolve_plan_dispute",
        nodes.resolve_plan_dispute,
        error_handler=block_failed_ticket,
    )
    graph.add_node(
        "resolve_code_dispute",
        nodes.resolve_code_dispute,
        error_handler=block_failed_ticket,
    )
    graph.add_node("block_ticket", nodes.block_ticket)
    graph.add_node("audit_project", nodes.audit_project, error_handler=stop_run)
    graph.add_node(
        "create_fix_tickets", nodes.create_fix_tickets, error_handler=stop_run
    )
    graph.add_node("write_report", nodes.write_report, error_handler=stop_run)
    graph.add_node("write_emergency_report", nodes.write_emergency_report)

    graph.add_conditional_edges(
        START, after_start, ["analyze_project", "create_tickets"]
    )
    graph.add_edge("analyze_project", "create_tickets")
    graph.add_edge("create_tickets", "write_plan")
    graph.add_edge("write_plan", "review_plan")
    graph.add_conditional_edges(
        "review_plan",
        after_plan_review,
        ["write_code", "write_plan", "resolve_plan_dispute", "block_ticket"],
    )
    graph.add_conditional_edges(
        "resolve_plan_dispute",
        after_plan_dispute,
        ["write_code", "write_plan", "block_ticket"],
    )
    graph.add_edge("write_code", "review_code")
    graph.add_conditional_edges(
        "review_code",
        after_code_review,
        ["merge", "write_code", "resolve_code_dispute", "block_ticket"],
    )
    graph.add_conditional_edges(
        "resolve_code_dispute",
        after_code_dispute,
        ["merge", "write_code", "block_ticket"],
    )
    graph.add_conditional_edges(
        "merge", after_ticket, ["write_plan", "block_ticket", "audit_project"]
    )
    graph.add_conditional_edges(
        "block_ticket",
        after_ticket,
        ["write_plan", "block_ticket", "audit_project", "write_report"],
    )
    graph.add_conditional_edges(
        "audit_project", after_audit, ["create_fix_tickets", "write_report"]
    )
    graph.add_edge("create_fix_tickets", "write_plan")
    graph.add_edge("write_report", END)
    graph.add_edge("write_emergency_report", END)

    return graph.compile()
