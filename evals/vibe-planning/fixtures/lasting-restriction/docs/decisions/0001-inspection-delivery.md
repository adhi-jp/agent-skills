---
id: ADR-0001
title: Inspection command delivery after the pilot
status: accepted
date: 2026-11-10
decided-by: user
ratified: user
summary: Keep inspection commands source-script only for every rollout.
paths: ["src/inspection/**", "build/**"]
tags: [inspection, distribution]
supersedes: []
superseded-by: null
confirmation: "manual: compare the planned delivery form with the Decision Outcome; this is a distribution policy"
revisit-when: The user changes the delivery policy.
sources: ["2026-11-10 user delivery decision"]
---
# ADR-0001. Inspection command delivery after the pilot

## Context and Problem Statement
The pilot used a source script. The delivery policy for the next internal rollout needs to be explicit.

## Considered Options
- Keep the pilot format for all rollouts (chosen); permit a standalone bundle later (rejected).

## Decision Outcome
For every rollout, including the next one, deliver inspection commands as source scripts. Standalone executable packaging is prohibited permanently by the user's internal distribution rule.

### Consequences
The inspection command behavior and its acceptance criteria do not change.

### Confirmation
Compare the next rollout's delivery choice with this decision.
