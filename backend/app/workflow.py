"""Two short graph runs, with a durable PostgreSQL review between them."""
from datetime import datetime, timezone
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from .diagnosis import diagnose


# Each entry is a label and a fictional outcome. No commands or network calls.
SCENARIOS = {
    "Slow queries": ("Use a cached query", "The mock query returned cached data."),
    "Queue saturation": ("Add a worker", "A mock worker drained the test queue."),
    "Deployment regression": ("Roll back a release", "The previous demo version passed a mock health check."),
    "Unavailable dependency": ("Switch to a replica", "The demo replica accepted a test request."),
    "Upstream timeouts": ("Enable a fallback", "The mock fallback returned a response."),
    "Database contention": ("Recycle the pool", "The demo pool accepted a test connection."),
    "Load imbalance": ("Rebalance traffic", "The mock router split traffic evenly."),
    "Retry amplification": ("Limit retries", "The mock client stopped after one retry."),
}


class State(TypedDict, total=False):
    db: Session
    windows: list
    result: dict
    status: str
    approved: bool
    comment: str


def investigate(state):
    # Older reports already contain a diagnosis but have no proposal yet.
    result = state.get("result") or diagnose(state["db"], state["windows"])
    status = "Normal" if result["status"] == "normal" else "Needs investigation"
    return {"result": result, "status": status}


def supported(result):
    if result.get("status") != "hypothesis" or result.get("title") not in SCENARIOS:
        return False
    sources = result.get("sources", [])
    citation = result.get("citation")
    if not isinstance(citation, int) or not 1 <= citation <= len(sources):
        return False
    quote = sources[citation - 1]["excerpt"]
    return quote.splitlines() == [result["title"], result["hypothesis"], result["check"]]


def propose(state):
    result = state["result"]
    action, _ = SCENARIOS[result["title"]]
    proposal = {"id": str(uuid4()), "action": action, "status": "Awaiting approval"}
    return {"result": {**result, "review": proposal}, "status": proposal["status"]}


def finish(state, status, outcome=None):
    result = state["result"]
    review = dict(result["review"])
    review.update(status=status, comment=state["comment"], outcome=outcome,
                  decided_at=datetime.now(timezone.utc).isoformat())
    return {"result": {**result, "review": review}, "status": status}


def simulate(state):
    _, outcome = SCENARIOS[state["result"]["title"]]
    return finish(state, "Simulated", outcome)


def reject(state):
    return finish(state, "Rejected")


def route(state):
    if "approved" not in state:
        return "investigate"
    return "simulate" if state["approved"] else "reject"


def after_investigation(state):
    return "propose" if supported(state["result"]) else END


graph = StateGraph(State)
graph.add_node("investigate", investigate)
graph.add_node("propose", propose)
graph.add_node("simulate", simulate)
graph.add_node("reject", reject)
graph.add_conditional_edges(START, route, ["investigate", "simulate", "reject"])
graph.add_conditional_edges("investigate", after_investigation, ["propose", END])
for step in ("propose", "simulate", "reject"):
    graph.add_edge(step, END)
workflow = graph.compile()
