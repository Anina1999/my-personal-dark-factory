import pytest
from pydantic import ValidationError

from factory.contracts import Finding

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

    with pytest.raises(ValidationError, match = "reproduce"):
        Finding(**data)

def test_finding_rejects_unknown_field():
    with pytest.raises(ValidationError, match = "color"):
        Finding (**VALID_FINDING, color="red")
