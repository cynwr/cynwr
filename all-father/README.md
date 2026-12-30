# All Father

**A personal automation system for investigating questions, reviewing evidence and deciding what to do next.**

[Run the examples](#run-the-examples) · [Read the field notes](experiments.md) · [Back to Liam’s projects](../README.md)

I wanted to give a worker a task, step away and come back to something I could verify. A job search taught me where that breaks down. I asked for remote analyst and automation roles. The worker returned ten companies and ten vacancies, counted twenty findings and marked the task complete. None of the ten job titles contained the requested terms.

That experience raises two separate questions. Did the worker run successfully? Did it deliver what I asked for? This first public release shows how I investigate the first question and check part of the second.

## System map

```mermaid
flowchart TD
    A["Typed request or Huginn voice input"] --> B["Bifröst · API"]
    B --> C["Brokkr · task execution"]
    C <-->|Context and findings| D["Muninn · memory"]
    C --> E["Heimdall · discovery"]
    C --> F["Local source investigation"]
    E --> G["Review results against the request"]
    F --> G
    G --> H["Owner decision"]
```

This is a conceptual map of the wider project. The public code covers two isolated pieces of Brokkr. The services, live queue, integrations and personal records stay private.

## Run the examples

Use Python 3.10 or later. The demo creates temporary fixtures and runs offline with the standard library. From the repository root, run

```sh
cd all-father
python3 demo.py
python3 -m unittest discover -v
```

### 1. Where is approval handled?

[Scanner](scan.py) · [Tests](test_scan.py) · [Demo](demo.py)

Search for `approve revision`. The demo deliberately places an exception at the top of a sample Python file. Importing it would fail. Brokkr parses the syntax tree and locates the function anyway.

| Evidence | Location | What I would inspect |
| --- | --- | --- |
| Python definition | `service.py:2` | How the revision is approved |
| Test definition | `test_service.py:1` | Which behaviour the test covers |
| JavaScript text | `panel.js:1` | Where the interface refers to approval |

The scanner distinguishes definitions from text matches. A matching name gives me a starting point. It cannot establish that the button calls the right function or that the test passes.

### 2. Did the investigation return a usable record?

[Execution prototype](execution.py) · [Tests](test_execution.py)

The second example sends a fictional vacancy through the same investigation twice. The contract requires a description excerpt, the original ID and a compensation field. Only the second result includes that field, explicitly set to unknown.

```text
Field missing: incomplete (0/1 accepted)
Pay unknown: complete (1/1 accepted)
```

The second record can move to review. Pay still needs confirmation. The prototype checks structure, count and identity when requested. It cannot establish whether evidence is accurate, recent or relevant. A remote-only search still needs an explicit test for remote status and title eligibility before counting results.

## Engineering log

| Date | Source and decision |
| --- | --- |
| 2026-12-13 | Brokkr worker snapshot. Extracted the source scanner so a reader can examine the evidence without running the private worker. |
| 2026-12-22 | Sequential execution reference. Adapted the contract engine and seven tests for an offline demonstration. |
| 2026-12-29 | First public code port. Added a synthetic demo and six scanner tests. Adjusted the public scanner to check the byte budget before reading and honour cancellation at the final progress check. |

**Scope of verification** · 13 tests cover these examples. The [earlier experiments](experiments.md) describe separate test runs. Changes here do not update the live deployment.

**Use and privacy** · Use the supplied fixtures or trusted local copies. Filename filters and path checks cannot guarantee that a folder contains no sensitive information. Reports include relative paths and identifiers. Inspect them before sharing.

**Development** · AI-assisted implementation and documentation. For the next port, record the source version, the problem, a synthetic input, the expected result and a failure case.
