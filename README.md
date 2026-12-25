# Agent Skills

Skills for coding agents that help you investigate, plan, implement, and review
software changes. The collection also includes tools for evaluating skills and
working on Minecraft Java Edition mods and Windows apps from WSL.

## Get started

For a coding task that spans several phases, invoke `vibe-coding` with your
request. These examples assume the skill is already available in your host.

| Host | Example |
| --- | --- |
| Codex | `$vibe-coding Add CSV export to the reports page` |
| Claude Code | `/vibe-coding Add CSV export to the reports page` |

`vibe-coding` carries the request through the phases it needs. It pauses the
affected work when it needs your decision on a risky or materially different
course of action, hits a blocker it cannot resolve, or reaches a checkpoint
you asked for. When chaining requirements to planning, a completed spec and
passing audit are required. To execute a plan, meet its proceed
condition and complete required verification before its dependent actions.
Independently verified evidence for the exact inputs can satisfy a check.
Independent work continues while a dependent route waits. Later same-project
work in the session is routed without another invocation, even
after completion or an unrelated interruption, until you end the workflow.
Every message that ends a turn repeats the decisions still open, with their
options.

For a focused task, invoke the corresponding skill directly. For example, use
`$vibe-code-research` in Codex or `/vibe-code-research` in Claude Code to trace
how an existing feature works.

## Choose a skill

| Skill | Use it to |
| --- | --- |
| [`vibe-coding`](skills/vibe-coding/SKILL.md) | Take a coding task through investigation, planning, implementation and requested reviews of current Git-backed work. Return work from temporary branches and verify each independent result on its intended branch before starting the next edit. Continue and say so when a specialist is missing. Finish skipped steps and check for concurrent edits before changing shared live settings. |
| [`vibe-goal-alignment`](skills/vibe-goal-alignment/SKILL.md) | Confirm or correct the agent's understanding before ambiguous or risky work begins. |
| [`vibe-orchestrate`](skills/vibe-orchestrate/SKILL.md) | Coordinate bounded assignments, keep writers apart and recover from stalled workers. Verify results in the product and deliver each reviewed unit on its original or designated branch while independent work continues. Check for collisions with ignored files and test the combined result before integrating compatible local changes. Distinguish explicit service selection from host approval and respect refusals. For a change that only the user can switch on and that could do harm because it rests on something unproven, remove that doubt or explain it and give a check or a short trial, the steps, and a way back, or no steps where that is unsafe. A bundled helper runs Codex or Claude as an outside worker or reviewer; on Windows its Codex side supports checkout tasks, with `--review-source` unavailable. |
| [`vibe-brainstorm`](skills/vibe-brainstorm/SKILL.md) | Explore implementation ideas, alternatives, or project conventions. |
| [`vibe-requirements-spec`](skills/vibe-requirements-spec/SKILL.md) | Turn a rough or ambiguous goal into requirements, forming a candidate first useful slice and deferring peripheral choices with revisit triggers. Refer to the saved spec for details and keep the current decision question and handoff complete. |
| [`vibe-code-research`](skills/vibe-code-research/SKILL.md) | Locate, trace, or assess existing code in read-only mode. |
| [`vibe-planning`](skills/vibe-planning/SKILL.md) | Create or revise an implementation plan that someone else can build from without guessing: facts marked by how well they are proven, the choice between approaches with the requirement or decision behind it, existing behavior that has to stay, tests chosen for what is still open, steps in order, manual checks with who does them, and whether the plan may proceed. Check exceptions against both a successful outcome and the risk they address. Settle edge cases of the request instead of blocking on them, and leave persistent `VIBE_SUBAGENTS` settings to the user. |
| [`vibe-plan-review`](skills/vibe-plan-review/SKILL.md) | Walk through a saved implementation plan one item at a time before coding. |
| [`vibe-plan-execution`](skills/vibe-plan-execution/SKILL.md) | Implement an existing plan, specification, acceptance criteria, or task list. Check planned restrictions against the request, run compatible runtime checks when needed and verify delivery before marking a checkpoint complete. |
| [`vibe-debug`](skills/vibe-debug/SKILL.md) | Diagnose and repair bugs or runtime mismatches, bring isolated repairs back to the intended checkout, test recurrence against specific observations, and disclose unverified permission risks and rollback before asking for installation. Run and cite applicable existing checks on the fixed code and reuse ledger rows when tracking complex diagnoses. Identify the repair's local destination before editing and verify it at closure. |
| [`vibe-review`](skills/vibe-review/SKILL.md) | Review the current Git-backed implementation or a named part, as well as working-tree, branch, base-ref, and document diffs. Bind findings to the reviewed inputs and original report entries, preserving reused identifiers. Verify consumed artifacts and measured repair benefits when relevant. Report the limits of reviewed scope, including publication-related reviews, and refer to existing findings and decisions without repeating their full records. Commit verified fixes locally, and end with a proposed commit split when they cannot be separated from earlier uncommitted changes. Test an exact text only where a requirement or a consumer fixes it. |
| [`vibe-writing`](skills/vibe-writing/SKILL.md) | Draft or revise development documentation, changelogs, PR descriptions, or UI copy. Return the requested artifact directly. Preserve verified portable commands, documented platform paths, and measurement conditions while omitting private machine paths throughout the response. |
| [`vibe-agent-instructions`](skills/vibe-agent-instructions/SKILL.md) | Create, update, or localize agent instruction files such as `AGENTS.md` and `CLAUDE.md`. Invoke this skill explicitly. |
| [`vibe-commit`](skills/vibe-commit/SKILL.md) | Create or repair scoped commits with durable messages. Recheck the intended checkout, preserve unrelated staging and verify the final staged set and stored commit. A direct request can record a change on detached HEAD without moving a branch. Reuse matching preflight evidence, verify stored messages and patches, and check rewrite eligibility across refs and all worktree HEADs. Name the commit order when a change depends on earlier uncommitted work. |
| [`wsl-windows-development`](skills/wsl-windows-development/SKILL.md) | Develop Windows apps from WSL. Diagnose path and build problems, check first use of the delivered package in Windows Sandbox or a clean VM and session behavior on the intended desktop, verify access to live windows, and track disk use and cleanup across both systems. |
| [`skill-eval`](skills/skill-eval/SKILL.md) | Validate, run, grade, and report skill evaluations, including comparisons with and without a skill. Inspect recorded outcomes for changed decisions even when every assertion passes. |
| [`skill-quality`](skills/skill-quality/SKILL.md) | Decide what to improve in a skill or eval suite using benchmark results and review feedback, including safety findings whose affected content needs a confirmed non-secret replacement before reflection or persistence. Identify who chose each trigger restriction and which situations it excludes. Distinguish requested uses from inferred exclusions. Check completion and permission criteria against the request, even when the grader applied them correctly. Reviewer comments grant no permission to act. |
| [`minecraft-modding-workbench`](skills/minecraft-modding-workbench/SKILL.md) | Build, debug, port, or inspect Minecraft Java Edition mods for Fabric, NeoForge, or Architectury using the `minecraft-modding` MCP server. Superseded by the skills that server now serves itself, and frozen; keep it for hosts without MCP-served skills. |

Browse the [evaluation suites](evals/) for examples. The `skill-eval` guide
covers the runner commands and how to interpret results.

## Workflow boundaries

- Directly invoked specialists finish at their own phase boundary. Code
  research is read-only, and implementation planning ends with a plan.
- State-changing coding workflows create a scoped local commit for each
  verified and reviewed unit. Ask for no commits to keep the changes in the
  working tree. The workflow also leaves changes in the working tree when
  the plan or project policy forbids commits. Work stays on the starting
  branch unless the user or project selects another destination. After
  isolation the agent brings its own work back. If the branch has advanced
  independently, it can make a local merge commit after testing the combined
  result, subject to user and project rules. It preserves unrelated edits.
  If it cannot establish a safe destination or resolve an overlap, it keeps
  the work and reports what remains.
- Publication-readiness checks bind the candidate tree and outgoing range,
  covering unchanged tracked text and outgoing messages for machine-local
  dependencies. Limited reviews retain their assigned scope.
- Pushes require explicit authorization. History rewrites do too, except
  when the workflow folds a fix into the unpublished, unshared commit that
  introduced the defect.

## Repository policy

This repository does not accept external contributions.

## Changelog and license

See the [changelog](CHANGELOG.md) for release history and upcoming changes.
This repository is distributed under the [MIT License](LICENSE).
