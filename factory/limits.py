from dataclasses import dataclass

from langgraph.errors import NodeTimeoutError
from langgraph.types import RetryPolicy
from pydantic import ValidationError


@dataclass(frozen=True)
class Limits:
    code_timeout: float = 30 * 60
    agent_timeout: float = 15 * 60
    network_attempts: int = 4
    timeout_attempts: int = 2
    answer_attempts: int = 3
    network_pause: float = 5


def retry_policies(limits: Limits) -> list[RetryPolicy]:
    return [
        RetryPolicy(
            retry_on=ConnectionError,
            max_attempts=limits.network_attempts,
            initial_interval=limits.network_pause,
            backoff_factor=3,
            jitter=False,
        ),
        RetryPolicy(
            retry_on=NodeTimeoutError,
            max_attempts=limits.timeout_attempts,
            jitter=False,
        ),
        RetryPolicy(
            retry_on=ValidationError,
            max_attempts=limits.answer_attempts,
            jitter=False,
        ),
    ]


def failure_text(error: Exception) -> str:
    if isinstance(error, ConnectionError):
        return "network error"

    if isinstance(error, NodeTimeoutError):
        return f"no answer in {error.run_timeout / 60:g} minutes"

    if isinstance(error, ValidationError):
        problems = []

        for item in error.errors():
            parts = [*item["loc"], item["msg"]]
            problems.append(": ".join(str(part) for part in parts))

        return f"wrong answer: {'; '.join(problems)}"

    raise error
