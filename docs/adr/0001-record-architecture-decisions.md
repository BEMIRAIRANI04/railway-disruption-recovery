# ADR-0001: Record architecture decisions

*   **Status:** Accepted
*   **Date:** 2026-12-19

## Context and problem statement

This is a research codebase that will be read by examiners and by future students. Design
choices (why epochs, why rollouts, why NumPy inference) are easy to forget and hard to recover
from code alone.

## Decision

We record every significant decision as an Architecture Decision Record in `docs/adr/`, using
the [MADR](https://adr.github.io/madr/) layout: context, options considered, decision and
consequences. Records are numbered, never deleted, and marked *Superseded by ADR-NNNN* when
replaced. Larger features start with a design document in `docs/design/`, reviewed with the
Elephant-Goldfish protocol; the ADRs then capture the individual decisions that came out of it.

## Consequences

*   A reader can find *why* the code looks the way it does without asking.
*   Each new decision costs a short page of writing.
