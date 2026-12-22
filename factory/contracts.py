from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Finding(Contract):
    severity: Literal["blocking", "minor"]
    where: str
    problem: str
    reproduce: str

class Plan(Contract):
    ticket_id: str
    changes: list[str] = Field(min_length=1)
    tests: list[str] = Field(min_length=1)
    risks: list[str]

class Implementation(Contract):
    ticket_id: str
    commit: str
