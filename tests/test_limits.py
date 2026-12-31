import asyncio

import pytest
from langgraph.errors import NodeTimeoutError
from langgraph.graph import START, StateGraph
from pydantic import ValidationError

from factory.contracts import Implementation
from factory.limits import Limits, retry_policies


def find_policy(error_type, limits):
    for policy in retry_policies(limits):
        if policy.retry_on is error_type:
            return policy


def test_default_timeouts_are_in_seconds():
    assert Limits().code_timeout == 1800
    assert Limits().agent_timeout == 900


def test_network_pause_grows():
    policy = find_policy(ConnectionError, Limits())

    assert policy.initial_interval == 5
    assert policy.backoff_factor == 3


def test_policies_use_the_given_limits():
    limits = Limits(
        network_attempts=5, timeout_attempts=6, answer_attempts=7, network_pause=8
    )

    assert find_policy(ConnectionError, limits).max_attempts == 5
    assert find_policy(NodeTimeoutError, limits).max_attempts == 6
    assert find_policy(ValidationError, limits).max_attempts == 7
    assert find_policy(ConnectionError, limits).initial_interval == 8


def test_pauses_are_not_random():
    assert not any(policy.jitter for policy in retry_policies(Limits()))


async def network_fails():
    raise ConnectionError("No internet")


async def agent_is_silent():
    await asyncio.sleep(60)


async def answer_is_wrong():
    Implementation.model_validate({})


async def our_code_has_a_bug():
    raise KeyError("commit")


@pytest.mark.parametrize(
    "problem, error_type, expected_calls",
    [
        (network_fails, ConnectionError, 4),
        (agent_is_silent, NodeTimeoutError, 2),
        (answer_is_wrong, ValidationError, 3),
        (our_code_has_a_bug, KeyError, 1),
    ],
)
async def test_langgraph_repeats_the_step(problem, error_type, expected_calls):
    limits = Limits(network_pause=0.01)
    calls = 0

    async def step(state):
        nonlocal calls
        calls += 1
        await problem()

    graph = StateGraph(dict)
    graph.add_node("step", step, timeout=0.05, retry_policy=retry_policies(limits))
    graph.add_edge(START, "step")

    with pytest.raises(error_type):
        await graph.compile().ainvoke({})

    assert calls == expected_calls
