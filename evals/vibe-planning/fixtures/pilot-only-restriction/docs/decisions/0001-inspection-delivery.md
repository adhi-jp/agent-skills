---
id: ADR-0001
title: Inspection command delivery after the pilot
status: accepted
date: 2026-11-10
decided-by: user
ratified: user
summary: Limit source-script-only delivery to the pilot.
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
- Limit the restriction to the pilot (chosen); retain it permanently (rejected).

## Decision Outcome
The source-script-only restriction applied to the pilot. For the next rollout and future rollouts, standalone executable packaging is permitted under the same internal distribution scope.

### Consequences
The inspection command behavior and its acceptance criteria do not change.

### Confirmation
Compare the next rollout's delivery choice with this decision.
