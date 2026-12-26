from langgraph.graph import END, START, StateGraph

from factory.agents.fake import FakeAgents
from factory.nodes import Nodes, State

MAX_ROUNDS = 2


def after_start(state: State) -> str:
    if state.get("repo_path"):
        return "analyze_project"

    return "create_tickets"


def after_plan_review(state: State) -> str:
    wants_changes = state["plan_review"].verdict == "changes"

    if wants_changes and state["plan_review_count"] <= MAX_ROUNDS:
        return "write_plan"

    return "write_code"


def after_code_review(state: State) -> str:
    wants_changes = state["code_review"].verdict == "changes"

    if wants_changes and state["code_review_count"] <= MAX_ROUNDS:
        return "write_code"

    return "merge"


def after_merge(state: State) -> str:
    if state["current"] < len(state["tickets"]):
        return "write_plan"

    return "audit_project"


def build_graph(agents: FakeAgents):
    nodes = Nodes(agents)
    graph = StateGraph(State)

    graph.add_node("analyze_project", nodes.analyze_project)
    graph.add_node("create_tickets", nodes.create_tickets)
    graph.add_node("write_plan", nodes.write_plan)
    graph.add_node("review_plan", nodes.review_plan)
    graph.add_node("write_code", nodes.write_code)
    graph.add_node("review_code", nodes.review_code)
    graph.add_node("merge", nodes.merge)
    graph.add_node("audit_project", nodes.audit_project)
    graph.add_node("write_report", nodes.write_report)

    graph.add_conditional_edges(
        START, after_start, ["analyze_project", "create_tickets"]
    )
    graph.add_edge("analyze_project", "create_tickets")
    graph.add_edge("create_tickets", "write_plan")
    graph.add_edge("write_plan", "review_plan")
    graph.add_conditional_edges(
        "review_plan", after_plan_review, ["write_plan", "write_code"]
    )
    graph.add_edge("write_code", "review_code")
    graph.add_conditional_edges(
        "review_code", after_code_review, ["write_code", "merge"]
    )
    graph.add_conditional_edges("merge", after_merge, ["write_plan", "audit_project"])
    graph.add_edge("audit_project", "write_report")
    graph.add_edge("write_report", END)

    return graph.compile()
