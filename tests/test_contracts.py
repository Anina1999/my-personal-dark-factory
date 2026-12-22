import pytest
from pydantic import ValidationError

from factory.contracts import Finding, Implementation, Plan, Review

VALID_FINDING = {
    "severity": "blocking",
    "where": "src/login.py:42",
    "problem": "Empty password is accepted",
    "reproduce": "uv run pytest tests/test_login.py",
}


def test_finding_accepts_valid_data():
    finding = Finding(**VALID_FINDING)

    assert finding.severity == "blocking"
    assert finding.where == "src/login.py:42"


def test_finding_rejects_unknown_severity():
    with pytest.raises(ValidationError, match="severity"):
        Finding(**{**VALID_FINDING, "severity": "huge"})


def test_finding_requires_reproduce():
    data = {**VALID_FINDING}
    del data["reproduce"]

    with pytest.raises(ValidationError, match="reproduce"):
        Finding(**data)


def test_finding_rejects_unknown_field():
    with pytest.raises(ValidationError, match="color"):
        Finding(**VALID_FINDING, color="red")


VALID_PLAN = {
    "ticket_id": "T1",
    "changes": ["Rejects empty passwords in src/login.py"],
    "tests": ["Empty passwords return an error"],
    "risks": [],
}


def test_plan_accepts_valid_data():
    plan = Plan(**VALID_PLAN)

    assert plan.ticket_id == "T1"
    assert plan.risks == []


@pytest.mark.parametrize("field", ["changes", "tests"])
def test_plan_rejects_empty_list(field):
    with pytest.raises(ValidationError, match="at least 1 item"):
        Plan(**{**VALID_PLAN, field: []})


def test_implementation_accepts_valid_data():
    implementation = Implementation(ticket_id="T1", commit="74ea802")

    assert implementation.commit == "74ea802"


def test_implementation_requires_commit():
    with pytest.raises(ValidationError, match="commit"):
        Implementation(ticket_id="T1")


VALID_REVIEW = {
    "ticket_id": "T1",
    "target": "74ea802",
    "verdict": "changes",
    "findings": [VALID_FINDING],
    "evidence": ["runs/demo/checks.log"],
}


def test_review_turns_findings_into_objects():
    review = Review(**VALID_REVIEW)

    assert review.findings[0].severity == "blocking"


def test_review_rejects_agreed_with_blocking_finding():
    with pytest.raises(ValidationError, match="blocking finding"):
        Review(**{**VALID_REVIEW, "verdict": "agreed"})


def test_review_accepts_agreed_with_minor_finding():
    minor = {**VALID_FINDING, "severity": "minor"}
    review = Review(**{**VALID_REVIEW, "verdict": "agreed", "findings": [minor]})

    assert review.verdict == "agreed"
