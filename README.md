# My Personal Dark Factory

An autonomous multi-agent system that takes one task and delivers tested, reviewed code, with no human input in between.

> **Status:** early development. Stage 1: orchestrator skeleton with fake agents.

## How it works

A Python program built with LangGraph controls the process: order, timeouts, retries, limits and merges. Six agents make the judgement calls: Manager, Plan Author, Plan Reviewer, Code Author, Code Reviewer and Project Analyzer.

Every run is designed to end as `done` or `blocked`, with a report.

The graph today:

```mermaid
graph TD
    START([Task]) -.->|existing project| analyze_project
    START -.->|new project| create_tickets
    analyze_project --> create_tickets
    create_tickets --> write_plan
    write_plan --> review_plan
    review_plan --> write_code
    write_code --> review_code
    review_code --> merge
    merge -.->|next ticket| write_plan
    merge -.->|all tickets done| audit_project
    audit_project --> write_report
    write_report --> END([Done or blocked])
```

All agents are still fake. Review rounds, limits and resume come next.

## Why I am building this

I am building this project to deepen my knowledge of Python, LangGraph and multi-agent systems. I come from JavaScript and TypeScript.

I write the code myself, step by step. Claude acts as a mentor: it explains the options, prepares tests and reviews my work. The working rules are in [CLAUDE.md](CLAUDE.md), and the reasons behind the technical choices are in [docs/decisions.md](docs/decisions.md).

## Background

This project is inspired by [my entry](https://github.com/Anina1999/buaild-it) in the [Starfield x BAND: Dark Factory](https://github.com/band-ai/starfield-buildathon-2026) hackathon. It is a new implementation with a different architecture, based on what I learned there.

It is an independent personal project, not affiliated with or endorsed by BAND or the hackathon organizers.
