# My Personal Dark Factory

An autonomous multi-agent system that takes one task and delivers tested, reviewed code, with no human input in between.

> **Status:** early development. Stage 1: orchestrator skeleton with fake agents.

## How it works

A Python program built with LangGraph controls the process: order, timeouts, retries, limits and merges. Six agents make the judgement calls: Manager, Plan Author, Plan Reviewer, Code Author, Code Reviewer and Project Analyzer.

Every run is designed to end as `done` or `blocked`, with a report.

All agents are still fake. Timeouts, retries, a budget and resume come next.

The whole run in short:


```mermaid
graph LR
    task([Task]) --> tickets[Split into tickets]
    tickets --> plan[Plan and review]
    plan --> code[Code and review]
    code --> merge[Merge]
    merge -.->|next ticket| plan
    merge -.->|no tickets left| audit[Final audit]
    audit -.->|serious problem, once| tickets
    audit -.->|otherwise| report([Report: done or blocked])
```

The next three diagrams show every step of the graph. A dotted arrow depends on a decision, a solid one is always followed. A rounded box with a step name continues in another diagram.

### 1. Plan a ticket

```mermaid
graph TD
    START([Task]) -.->|new project| create_tickets
    START -.->|existing project| analyze_project
    analyze_project --> create_tickets
    create_tickets --> write_plan
    write_plan --> review_plan
    review_plan -.->|changes| write_plan
    review_plan -.->|agreed| write_code([write_code])
    review_plan -.->|no agreement| resolve_plan_dispute
    review_plan -.->|last try failed| block_ticket([block_ticket])
    resolve_plan_dispute -.->|reviewer is right| write_plan
    resolve_plan_dispute -.->|author is right| write_code
    resolve_plan_dispute -.->|cannot continue| block_ticket
```

### 2. Write the code

```mermaid
graph TD
    write_code --> review_code
    review_code -.->|changes| write_code
    review_code -.->|agreed| merge([merge])
    review_code -.->|no agreement| resolve_code_dispute
    review_code -.->|last try failed| block_ticket([block_ticket])
    resolve_code_dispute -.->|reviewer is right| write_code
    resolve_code_dispute -.->|author is right| merge
    resolve_code_dispute -.->|cannot continue| block_ticket
```

### 3. After a ticket

```mermaid
graph TD
    merge -.->|next ticket| write_plan([write_plan])
    merge -.->|next ticket needs a blocked one| block_ticket
    merge -.->|no tickets left| audit_project
    block_ticket -.->|next ticket| write_plan
    block_ticket -.->|next ticket needs it| block_ticket
    block_ticket -.->|no tickets left| audit_project
    block_ticket -.->|nothing merged| write_report
    audit_project -.->|blocking problem, first time| create_fix_tickets
    audit_project -.->|clean or second audit| write_report
    create_fix_tickets --> write_plan
    write_report --> END([Done or blocked])
```


## Why I am building this

I am building this project to deepen my knowledge of Python, LangGraph and multi-agent systems. I come from JavaScript and TypeScript.

I write the code myself, step by step. Claude acts as a mentor: it explains the options, prepares tests and reviews my work. The working rules are in [CLAUDE.md](CLAUDE.md), and the reasons behind the technical choices are in [docs/decisions.md](docs/decisions.md).

## Background

This project is inspired by [my entry](https://github.com/Anina1999/buaild-it) in the [Starfield x BAND: Dark Factory](https://github.com/band-ai/starfield-buildathon-2026) hackathon. It is a new implementation with a different architecture, based on what I learned there.

It is an independent personal project, not affiliated with or endorsed by BAND or the hackathon organizers.
