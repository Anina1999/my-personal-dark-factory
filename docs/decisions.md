# Decisions

## 2026-12-22: Use uv for Python and packages

**Decision:** Use `uv` instead of `pip` and `venv`.

**Why:** One tool manages the Python version, the packages and the lockfile, so the project installs the same way on every machine.

**Trade-off:** One more tool to install.

## 2026-12-22: Validate every agent answer with Pydantic

**Decision:** Every agent answer must match a Pydantic contract. If it does not, the code rejects it.

**Why:** Agents make mistakes and the next step should not work with a wrong or unclear answer.

- `Review.target`: a plan review has no commit yet, so the field holds a plan version or a commit id.
- Contradictions: a review that says `agreed` but has a blocking finding is rejected, because we cannot know which part is true.
- Unknown fields: the code expects an exact format, so an extra or misspelled field is an error.

**Trade-off:** A small typo rejects the whole answer, and a retry costs time and money.

## 2026-12-24: Build the graph with fake agents first

**Decision:** I use fake agents until the graph works, then replace them with real ones, one at a time. The tests keep using the fake ones.

**Why:** I can see the whole flow working before spending a dollar on real agents. If something breaks, I know it is the graph, not the model.

**Trade-off:** Fake agents do not prove that real agents think well, answer in the right format or finish on time.

## 2026-12-25: Let LangGraph run the process

**Decision:** LangGraph controls the flow between the agents. The code decides what the next step is, not an agent.

**Why:** An agent can forget whose turn it is or choose the wrong step. Code follows the same rules every time, and tests can check the order. The graph can also be drawn as a diagram, so the flow is easy to see.

**Trade-off:** A step without an outgoing edge ends the run early with no error, so the tests must check the order of the steps.

## 2026-12-30: Limit the review rounds

**Decision:** A plan or a commit goes back to its author at most twice. Then the Manager decides: the author is right, the reviewer is right (one last try) or the ticket is blocked. The final audit can send work back once.

**Why:** Two agents can disagree forever, and every round costs time and money. The code counts the rounds, because an agent can lose count.

- A blocked ticket keeps its reason and does not stop the tickets that do not need it.
- If the Manager overrules a reviewer, the review still goes into the report.
- The report cannot say `done` while there is a blocked ticket or an open blocking finding.

**Trade-off:** A ticket may be blocked even though one more round could have solved it. I will check the limits after the first real runs.

## 2026-12-30: Never wait for a human during a run

**Decision:** The factory does not ask a human anything during a run. What it cannot solve ends as `blocked`, with a reason in the report.

**Why:** The goal is a dark factory: I give it a task and come back to a finished result. A question in the middle would stop the whole run until I answer.

**Trade-off:** Some tickets will be blocked that one short answer from me could have solved.
