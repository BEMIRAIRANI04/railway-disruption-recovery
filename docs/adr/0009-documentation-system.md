# ADR-0009: Diátaxis documentation built with MkDocs Material

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

Readers come with different needs: a new student wants a first run, a user wants a command, an
examiner wants the reasoning, and a developer wants the API. One long README serves none well.

## Decision

*   Organise `docs/` by the [Diátaxis](https://diataxis.fr/) framework: `tutorials/`
    (learning), `how-to/` (tasks), `reference/` (facts: API, configs, outputs) and
    `explanation/` (understanding: architecture, method). Design documents and ADRs sit
    beside them.
*   Build the site with [MkDocs Material](https://squidfunk.github.io/mkdocs-material/).
    API reference pages are generated from docstrings by
    [mkdocstrings](https://mkdocstrings.github.io/) with static analysis, so the compiled
    module is not needed to build the docs.
*   Architecture diagrams follow the [C4 model](https://c4model.com/) (context, containers,
    components) and are written in Mermaid so they live in version control.

## Consequences

*   Each page has one job and stays short (the 300-line rule applies to docs too).
*   Docstrings become user-facing, so they are written for readers, not only for linters.
