from typing import Literal

from pydantic import BaseModel, ConfigDict

class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")

class Finding(Contract):
    severity: Literal["blocking", "minor"]
    where: str
    problem: str
    reproduce: str

