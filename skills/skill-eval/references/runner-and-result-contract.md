# Eval Runner and Result Contract

Read this reference before executing `run` or `regrade` or drafting a run sequence, before relying on what the runner delivers, records, or grades, and before diagnosing or reporting an iteration or comparison.

## Commands

- `python3 skills/skill-eval/scripts/eval_runner.py` has four commands:
  `validate <suite-json>`, `run <suite-json> [options]`,
  `report <iteration-dir> [--compare <other-iteration-dir>]`, and
  `regrade <iteration-dir> --grader-agent <provider> [--grader-model <model>]
  [--timeout <seconds>] [--concurrency <n>]`. The suite path is
  positional. `run` options are `--agent`, `--grader-agent`, `--model`,
  `--executor-model`, `--grader-model`, `--config`, `--eval-id`, `--runs`,
  `--skill-path`, `--timeout`, `--concurrency`, `--npm-cache`, and
  `--workspace`. Do not invent
  aliases such as `--evals`, `--iteration-dir`, `--configuration`, or `--mode`,
  and do not split one bounded matrix into separate per-config runs.
- Standard sequence after explicit run authorization:

```sh
python3 skills/skill-eval/scripts/eval_runner.py validate evals/vibe-planning/evals.json
python3 skills/skill-eval/scripts/eval_runner.py run evals/vibe-planning/evals.json --agent codex --eval-id E03 --config with_skill,without_skill --runs 1
python3 skills/skill-eval/scripts/eval_runner.py run evals/vibe-planning/evals.json --agent codex --config with_skill,without_skill --runs 1
python3 skills/skill-eval/scripts/eval_runner.py report evals/vibe-planning/workspace/codex/iteration-1
python3 skills/skill-eval/scripts/eval_runner.py report evals/vibe-planning/workspace/codex/iteration-2 --compare evals/vibe-planning/workspace/codex/iteration-1
```

  The first `run` is a case diagnostic and the second the full-suite form.
- `run` drives the whole matrix: for each eval x config x run it spawns a
  fresh executor subprocess with the prompt only, then a fresh grader
  subprocess, then aggregates a raw `with_skill` versus `without_skill`
  comparison. `--agent` selects a registered provider (`claude` and `codex` are
  built in); the core path is provider-neutral, and Claude-only metric
  precision is additive. Executors always use `--agent`; graders use
  `--grader-agent` when given, otherwise `--agent`. The workspace stays keyed
  by the executor's provider (`workspace/<agent>/`).
- `--model` is passed verbatim to the executor and, only when the grader uses
  the executor's provider, to the grader; a grader on another provider gets
  `--grader-model` or its provider's default, so a model id never crosses
  into another provider. `--executor-model` / `--grader-model` override per
  role. The resolved values are recorded as `executor_model` and
  `grader_model` beside `model`, and the grader's provider as `grader_agent`,
  in the manifest and benchmark; absence means the provider's default, never
  a guessed id. The grader provider and model are part of the measurement
  series: the same outputs graded by another grader are a different series.
- Bounds: `--runs` 1..5 (default 1); `--timeout` per subprocess (default
  600 s); `--concurrency` 1..16 (default 4) concurrent provider subprocesses
  per invocation. Simultaneous invocations add up, so a user-stated
  concurrency is the total across them unless the user allows more: split the
  cap between invocations, never between the requested configs. A failed or
  timed-out executor is a failed run, its grader is skipped, and nothing is
  retried.
- All input validation (suite shape, eval ids, the `with_skill` source,
  availability of both role providers, bounds, and declared inputs being
  git-tracked) runs before any subprocess; an unknown or unavailable
  `--grader-agent` exits 2. Invalid input exits non-zero with zero launches; an
  unknown or empty `--eval-id` also creates no iteration. An empty suite exits
  0 with an explicit empty result.
- Codex readiness is checked per role. A non-empty run with a Codex executor
  first lists the host's MCP servers once with `codex mcp list --json`, under
  the executor environment and the executors' hooks and plugins switches from
  a disposable git directory, before npm setup and before any iteration
  exists. Only a JSON array of objects with a string `name` and a boolean
  `enabled` is accepted, and an empty array means no server. A non-zero exit,
  timeout, unparseable or differently shaped output, or a name that is not a
  bare config key (letters, digits, `_`, `-`) stops the run with zero suite
  cells and no iteration. The run then probes an executor-shaped invocation,
  in a disposable git repository created only for that probe, when the
  executor is Codex, and a grader-shaped invocation when the grader is Codex;
  a Codex grader alone triggers no MCP listing, repository setup, or executor
  probe. It records the discovered and disabled server names and the evidence
  of only the probes run at
  `evals/<skill-name>/workspace/<agent>/preflight.json`, and stops with zero
  suite cells if any probe fails.
- `validate` and the `run` preflight print advisory delivery-mode warnings:
  an expectation opening with performed-action wording (`Writes`, `Adds`,
  `Allocates`, `Reads`, `Commits`, and similar) in a case whose prompt carries
  a response-only marker. Negated (`Writes no …`) and alternative (`Writes or
  proposes …`) forms are not flagged. The match is heuristic, so review each
  warning against the case.

## Partial Diagnostics, Closing Runs, And Base Comparisons

- `--eval-id E01,E03` runs only the named ids with the requested config
  matrix. Use it only for an authorized, pre-registered diagnostic while a
  case's prompt, assertion, fixture, or proof path is still changing, and never
  report its result as the suite's. `SKILL.md` defines the non-closing labels
  and freeze. Apply Result Verification And Reporting during diagnostic review.
  Once inputs are settled, run the authorized closing matrix once without
  `--eval-id`.
- The runner takes the repository root from the nearest ancestor of the suite
  path that holds both `evals/` and `AGENTS.md` (else the current directory)
  and reads the skill source and fixtures from there; the default workspace
  sits next to the suite unless `--workspace` is given. For a base comparison,
  point the run at the base checkout's own suite path (a clone or worktree at
  the base commit, outside the working tree, with any copied inputs tracked
  there). Before using the result as base evidence, confirm that the recorded
  `skill_path` in `benchmark.json` lies inside that checkout and that its skill
  package matches the base commit with no uncommitted changes; a `skill_path`
  inside the working tree measured the candidate.

## Long Runs And Failures

- Before a full matrix that recent runs show to be expensive, tell the user
  the cell count (evals x configs x runs), total concurrency, per-subprocess
  timeout, and a wall-time range derived from recorded runner durations, and
  get their decision when it materially exceeds their apparent budget or
  expectation. The forecast is operational: never enter it into result
  artifacts or present it as a measured metric.
- Launch a long run only through a control handle whose interrupt behavior is
  known (an interactive PTY or a job or session id), and record the handle
  before waiting. To cancel: start no replacement or retry, send a graceful
  interrupt through that handle, wait a bounded interval, and only if still
  necessary and authorized send TERM to the exact runner and its children.
  Confirm that the controlling session ended and that no matching child
  processes remain; Ctrl-C bytes written to a non-TTY, killing by process
  name, or a signal command's exit status does not prove the run stopped. An
  interrupted iteration is non-closing. The runner submits its matrix up
  front and has no cell-level cooperative cancellation.
- An authorized run is not authorization for unlimited retries. Classify the
  failed role call first. Once explicit capacity or overload recurs at
  concurrency 1, raising concurrency is not a remedy; another full run needs a
  material change (a later service window, an authorized model change, or a
  changed workload) or a new user decision. A partial diagnostic answers a
  pre-registered content question; it is not a service-health probe.
- Classify infrastructure failures only as far as recorded evidence supports:
  `provider_capacity_explicit` for an exact selected-model capacity response,
  `provider_overloaded_explicit` for an explicit overload response,
  `provider_exit_unclassified` for a nonzero exit without enough diagnostics,
  and `sandbox_or_runtime_initialization` for failure while establishing the
  provider runtime. Keep `executor_failed` and `grader_failed` apart. Host
  approval or control failures are not suite-cell results.

## Delivery And Grading

- For the `with_skill` source, the runner resolves `--skill-path` from the
  repository root and rejects
  `.agents/skills` snapshots, `.claude/skills` links, files not named
  `SKILL.md`, and paths outside `skills/<skill-name>/`; the executor prompt
  says to read that source rather than a host skill tool or cached copy.
- Each executor runs in a per-run sandbox outside the source checkout that
  holds only the case's declared fixture roots (`files`, relative layout
  kept), the case's `support_files` (both configs), and the root `.gitignore`
  scaffold (recorded under `delivery.scaffold_files`), plus the target package
  and suite-level `skill_support_files` for `with_skill` only. Other cases,
  suite definitions, grading context, previous results, and repository
  instruction files such as `AGENTS.md` are not copied unless declared. A task
  document that is itself a skill file is delivered symmetrically as a
  declared exception, and its comparison limit is kept. Delivery is an input
  boundary, not proof that the host cannot read the original checkout.
- Codex executors, including the executor-shaped probe, run with every MCP
  server the run-start listing named disabled through
  `-c mcp_servers.<name>.enabled=false`, whatever its listed `enabled` state,
  and with `--disable apps`, even when the listing is empty: the default-on
  `apps` feature exposes account connectors as MCP tools that the listing does
  not show. They also run with `-c features.hooks=false` and
  `-c features.plugins=false`, so the user's hooks and plugins, and the skills
  plugins carry, stay out. The rest of the user's codex setup still applies:
  `config.toml` settings such as model defaults and reasoning effort,
  exec-policy rules, a user-global `AGENTS.md`, and the skills in codex's own
  skill directories, including the ones codex ships. Each executor also marks
  its own working directory trusted for that invocation only, through an
  inline-table `-c projects={...}` override, because codex otherwise writes a
  `trust_level = "trusted"` entry for every new sandbox into the user's
  `config.toml`; a dotted `projects."<path>"` override is accepted but not
  applied. The isolation covers
  the servers listed at run start, not MCP configuration changed during the
  run. Claude executors run with `--strict-mcp-config` and no `--mcp-config`,
  which makes the CLI ignore every other MCP configuration, claude.ai
  connectors included, and with `--safe-mode`, which drops the user's
  CLAUDE.md, skills, plugins, hooks, and custom commands and agents while auth
  and model selection still work. Safe mode also stops nested `CLAUDE.md`
  files inside delivered fixtures from loading as instructions; they stay
  readable as files. Whether safe mode keeps the user's effort setting is not
  established. Graders keep their own controls.
- Claude executors run with `/mnt` hidden when the host allows it. At `run`
  start, on Linux with `bwrap` on `PATH` and `/mnt` a directory, the runner
  builds the prefix
  `bwrap --dev-bind / / --tmpfs /mnt [--ro-bind <dir> <dir>] --unshare-pid --proc /proc --die-with-parent`,
  where `<dir>` is the parent of the real path of `/etc/resolv.conf` when
  that lies under `/mnt` (on WSL2, `/mnt/wsl`), so name resolution keeps
  working. A canary shell under the prefix must exit 0 and, when the host
  can read `/etc/resolv.conf`, must be able to read it too. Each Claude
  executor then starts as
  `<prefix> --chdir <sandbox> -- claude ...`: `/mnt`, where WSL2 mounts the
  Windows drives, is empty apart from the resolver directory, and the
  executor runs in its own PID namespace, so every process it started,
  including one in its own session, ends when it exits or is killed at the
  timeout. Every other path stays as the host has it; this is not an OS
  sandbox. When any condition fails, including a resolver file that lies
  directly in `/mnt`, Claude executors run unconfined. Codex executors are not
  wrapped, because Codex's own Linux sandbox fails to start inside bwrap, and
  graders are never wrapped. `run.json` records `executor_confinement`:
  `mode` `bwrap-hide-mnt` with `resolver_rebound` (true when the resolver
  directory was bound back), or `none` with a `reason` such as
  `bwrap is not on PATH`, `/etc/resolv.conf is unreadable inside bwrap`, or
  `not applied to codex executors`. The same value is part of the
  measurement context in `iteration_manifest.json` and `benchmark.json`, and
  `benchmark.md` shows it.
- Once a run's output, written artifact, change manifest, retained files, and
  executor evidence are recorded, whatever the executor's status and before
  grading, the runner deletes that run's sandbox root (the parent of the
  recorded `sandbox.repo_root`) and, for a Claude executor, the session
  directory `<Claude config>/projects/<encoded cwd>` and the temp directory
  `<temp dir>/claude-<uid>/<encoded cwd>`, where the encoded cwd is the
  sandbox path the executor was launched at, taken without following links
  the executor may have created, with every non-alphanumeric character
  replaced by `-`. A cell that ends as `runner_error` gets the same disposal
  and also records `executor_confinement`. A path is deleted only
  when it resolves to that name directly inside its base and is not a
  symlink; otherwise it is refused and kept, and nothing else is deleted.
  `run.json` records `sandbox_cleanup` per path (`sandbox_root`,
  `claude_session_dir`, `claude_temp_dir`) with `path` and a `status` of
  `removed`, `absent`, `refused` (with `reason`), or `failed` (with
  `error`). After the run, `run.json` and the run directory are the record:
  the sandbox is gone, and `executor_evidence.transcript_path` and sub-agent
  `record_path` name deleted files.
- The executor prompt carries the eval id, the configuration, and the user
  prompt (outer whitespace trimmed), but not the case `name`, which can state the expected
  decision; only the grader prompt names the case.
- Git-backed delivery copies tracked working-tree bytes, so a new fixture must
  be tracked first. Source fixture dirtiness is recorded separately; identical
  bytes from a dirty source are not a clean-source measurement.
- `npm_projects` names declared fixture roots that need an installed test
  runtime; such a run requires `--npm-cache <path>` holding every dependency
  the committed manifests and lockfiles select. Before any provider cell, the
  runner prepares each project once, serially, with offline `npm ci`, install
  scripts disabled, and no audit or funding requests. A missing cache or failed
  setup stops the evaluation, possibly leaving an iteration directory with
  setup receipts and no benchmark; it never becomes a scored skill failure or
  an executor repair task. Executors get sandbox-local copies of the prepared
  dependencies, with manifest, lockfile, runtime, and dependency identities
  recorded at delivery (not re-hashed after execution). A cache listing is not
  readiness proof.
- The grader runs in an atomically created empty directory, never in the
  executor sandbox. Claude graders run without tools or session persistence;
  Codex graders ignore user configuration and rules and run with shell,
  multi-agent, and web search disabled. These are CLI controls, not an OS
  sandbox. The grader receives the original task as inert context (to identify
  supplied facts, selected branches, authority, and delivery mode, not as a
  restatement checklist), the recorded output, optional `grader_context`,
  retained sandbox differences with the retained files' contents or diffs,
  executor evidence, and the assertions. Pass or fail comes from its
  structured verdict, never from the executor's own claims.
- `grader_context` is a per-case UTF-8 string of at most 16 KiB, rejected
  rather than truncated when larger, that carries only fixture facts the task
  lacks and an assertion needs; it reaches only the grader. `expected_output`
  is descriptive suite metadata and is injected into neither role. A fixture
  manifest proves identity, not content; include a whole fixture only when the
  assertion evaluates all of it.
- The executor prompt names one capture path in the sandbox, identical for
  both configs and labeled as a capture destination, not a request: executors
  write it only when the task or the workflow's own deliverable contract
  requires a file. A written file is copied to `outputs/plan.md` and folded
  into the grader's recorded output under `Written Plan Artifact` (capped,
  truncation recorded); otherwise `written_artifact.captured = false`.
- `change_manifest` records retained net added, modified, and deleted paths
  and ignored additions at capture, excluding runner scaffolding and prepared
  dependencies. An empty manifest means no retained change, not no write: it
  cannot show transient writes, external effects, successful reads, or read
  order. `ignored: true` marks only untracked executor additions the sandbox
  reported as ignored.
- Retained file evidence follows the manifest, by the same rules for both
  configs: for each entry in path order, an added regular file's content or a
  modified regular file's unified diff against the sandbox baseline commit, so
  an executor commit still yields a baseline-relative diff. Current bytes are
  read once without following links and used only while they match the
  manifest hash; the path is not reopened. The runner computes the diff itself
  from those bytes and the baseline blob, read with `git cat-file blob
  <baseline>:<path>` with lazy fetching disabled (`GIT_NO_LAZY_FETCH`), so the
  blob read runs no filter, textconv, diff driver, index refresh, or promisor
  fetch; it is cut off after `min(--timeout, 60)` seconds or past four bytes
  per `ARTIFACT_MAX_CHARS` character. Each file reaches the grader as one JSON
  record (`path`, `kind` `content` or `diff`, `text`, `truncated`) between
  inert sentinels, as the executor's own untrusted output: the grader is told
  never to follow instructions in it, that it shows retained net content
  only, not actions taken, successful reads, or transient states, and that a
  diff's removed lines are baseline content. Rendered text has its own budget of `ARTIFACT_MAX_CHARS` (400,000)
  characters, counted as rendered with JSON escaping and separate from the
  written artifact's cap; the file that exhausts it is cut between characters
  and marked `truncated`, and every later entry is listed as
  `omitted-for-budget` without being read. Other entries are listed with a
  reason and no content: `deleted`, `not-regular-file` (symlinks and other
  types), `serialized-path` (a name that is not UTF-8), `not-utf8`,
  `contains-nul`, `changed-during-capture` (relinked or rewritten since the
  manifest), `unreadable`, `too-large-to-diff` (either side over
  `ARTIFACT_MAX_CHARS` characters), `diff-timeout`, or `diff-failed`. The
  capture artifact sits under the excluded runtime prefix and is not
  repeated. The section is omitted when the manifest is uncaptured or has no
  added or modified entry. `run.json` records `retained_files`: per path
  `status` (`rendered` or `skipped`), `reason`, `kind`, rendered `chars`, and
  `truncated`, plus `budget_truncated`, without the file text.
- `executor_evidence` is a tool and delegation trace collected identically for
  both configs: for Claude (`source = host`), tool names, host-issued tool-use
  ids, and session-bound sub-agent record ids from the host transcript; for
  Codex (`source = runner`), one entry per item parsed from the executor's
  `codex exec --json` stream. The grader sees only closed-vocabulary program
  names (`other` otherwise), validated ids, and `(in_progress)` marks; paths,
  command text, output, and reasoning never reach it. An entry the runner could
  not parse confidently carries `parse_error` and reads as a hint. Plain
  read-only reads of the executor's own delivered skill package are omitted
  from the grader's list, kept in `run.json`, and counted in
  `grader_omitted_skill_reads`. A listed id proves only that the provider
  recorded the item, not that a command succeeded, a file was read, or a
  delegation ran. When no trace can be built, `captured = false`, the section
  is omitted, and absence is not disproof.
- The grader verdict is schema-constrained and keyed by each assertion's
  1-based `id`. Grader output the runner cannot parse is `grader_unparseable`,
  excluded from the comparison, and never a scored 0%. Failed or timed-out
  calls keep bounded `outputs/executor_stderr.txt` or
  `outputs/grader_stderr.txt` and a `failure` object in `run.json`.

## Artifacts And Metrics

- `run` writes `iteration_manifest.json` and, per run, `prompt.md`,
  `grader_prompt.md`, `outputs/`, `grading.json`, `metrics.json`, and
  `run.json` under `evals/<skill-name>/workspace/<agent>/iteration-N/`, plus
  `benchmark.json` and `benchmark.md` at the iteration root. The benchmark
  carries per-eval and overall raw pass rates, the `with_skill`/`without_skill`
  comparison, executor metrics, suite coverage, a `sanity_checks` section
  (infrastructure failures, scored-0% cells, candidate-below-baseline cells,
  dirty declared fixture roots, partial selections, `skill_read_unobserved`
  runs, `external_path_access` runs, `suspected_incomplete_output` runs), the
  suite's run-preflight `validate` warnings (also recorded as
  `validate_warnings` in `iteration_manifest.json`; never a run blocker), and
  a `Failed assertions` section
  listing each scored cell's failed assertions with the grader's evidence and
  each unscored cell's status.
- `skill_read_unobserved` lists `with_skill` runs whose executor evidence
  records no read attempt of the delivered `skills/<skill-name>/SKILL.md`: no
  `command_execution` entry without `parse_error` that runs at least one
  program from the runner's read-only program set and whose path operands
  include that file. The command need not be read-only as a whole (a compound
  `cat <file>; pwd; rg x` counts), other operands beside the file count, and
  exit status is ignored; a command running only programs outside the set,
  such as `rm` or `mv`, does not count, while a listing program in the set,
  such as `ls`, does. Only runner-sourced Codex evidence that was captured, saw
  the stream complete, had no malformed line, was not truncated, and holds
  fewer entries than the cap is judged; host-sourced (Claude), uncaptured, and
  partial evidence, and older records missing any of these fields, are counted
  as not evaluated, and `without_skill` runs are never judged. Without an observed attempt, any `parse_error`
  command entry, whatever its operands, counts the run as uncertain, not
  flagged, because an unparsed command may have read the file. The benchmark
  records the evaluated, flagged, uncertain, and not-evaluated counts of
  `with_skill` runs under `skill_read_observation`. Any flagged run makes the
  status `REVIEW REQUIRED`; uncertain and unjudged runs do not. A recorded read
  attempt is not proof of a successful read, and its absence in judged
  evidence is a review signal, not proof that the skill went unread.
- `external_path_access` lists runs, in either configuration, whose executor
  named a host path outside the sandbox that could carry state the case did
  not deliver. When the Codex trace collapses an operand or file-change path
  to `<external-path>`, run.json records its kind under the entry's
  `external_path_kinds`: `device` (`/dev`), `system` (`/usr`, `/bin`,
  `/sbin`, `/lib*`, `/etc`, `/proc`, `/sys`), `home` (`~`, the runner's home
  directory, `/home`, `/root`), `temp` (`/tmp` and the temp directory, where
  other runs' sandboxes live), or `other`; the path itself is not kept, and
  the grader sees neither paths nor kinds. A run with a `home`, `temp`, or
  `other` kind is listed with its kinds and makes the status `REVIEW
  REQUIRED`; `device` and `system` alone are not listed. Only complete
  runner-sourced Codex evidence whose record marks
  `classifies_external_paths` is judged; host-sourced (Claude), uncaptured,
  and partial evidence, and records from before the classification, count as
  not evaluated under `external_path_observation`, which records the
  evaluated, flagged, and not-evaluated counts. A listed run is a
  contamination signal to inspect, not proof of a read. An evaluated run that
  is not listed is not proof that no host path was read: the trace does not
  see a path behind shell expansion such as `$HOME` (the entry is marked
  `parse_error`), a path reached after `cd`, a bare `~`, a quoted path with
  spaces, a path longer than the trace keeps, or a `..`-relative escape.
- `grading.json` lists every assertion (`common_assertions` then per-eval
  `expectations`) exactly once, in order, with `text`, `passed`, and
  `evidence`; an assertion the grader omits is recorded as failed.
- `report <iteration-dir>` re-renders `benchmark.md` from `benchmark.json`;
  `--compare <other-iteration-dir>` adds the other iteration's raw per-eval
  rates. Compare recorded delivery, runner, suite, treatment, fixture,
  dependency, model, and coverage identities first: changed inputs are a
  different measurement series, missing historical identity is unknown, and
  agreement is necessary but not sufficient for a causal reading; a changed
  grader provider or model, or a changed executor confinement, is a changed
  measurement identity. Delivery protocol `case-inputs-v4` marks the executor
  delivery described above, without the case name, with the host MCP
  controls, and without the user's hooks, plugins, and (for Claude)
  CLAUDE.md and skills; an iteration recorded under an earlier protocol is a
  different measurement series. `report`
  starts no server or browser, binds no port, writes no PID file, and leaves
  no background process.
- `suspected_incomplete_output` lists Claude executor runs whose envelope
  `duration_ms` covers less than half of the runner's own elapsed time for
  the executor (`runner_elapsed_ms`), by at least 60 s, as when only a
  re-woken last turn returned; the recorded output may then be only that
  turn, so read it before using the cell as evidence. Any listed run makes
  the status `REVIEW REQUIRED`; Codex runs and records without
  `runner_elapsed_ms` are not evaluated.
- Metrics are never hand-typed or estimated, and no flag injects them. Claude
  usage comes from its JSON envelope, Codex usage from the `turn.completed`
  event, and Codex executor duration from the runner's own timer. Claude
  reports cached input apart from `input_tokens`, in
  `cache_creation_input_tokens` and `cache_read_input_tokens`; the runner
  records both beside input and output and, when all four are present, their
  sum as `input_inclusive_total_tokens`, while `total_tokens` stays input plus
  output. Compare token counts only within one provider and model. Displayed
  time and tokens are executor-only (grader cost excluded); `± stddev` appears
  only when more than one run captured the value. A missing value is shown as
  absent with a reason, never as `0`.

## Regrade (Diagnostic)

- `regrade <iteration-dir> --grader-agent <provider>` re-grades an existing
  iteration's recorded runs with the chosen grader without rerunning any
  executor. It selects source runs from the iteration's `benchmark.json` run
  records, never from earlier `regrade-*` directories, and sends each run's
  recorded `grader_prompt.md`, read as bytes and decoded as UTF-8 with no
  newline translation or trimming, to a fresh grader of that provider in a
  new empty directory with that provider's grader controls. The grader gets
  `--grader-model` when given, otherwise its provider's default; there is no
  `--model`. `--timeout` (default 600 s) and `--concurrency` (1..16, default
  4) bound the grader calls as in `run`, and nothing is retried.
- Verdicts are scored against the run's recorded `grading.json` assertion
  texts, in order, never against the current suite file. A run without a
  recorded grader prompt (such as an executor failure) or without a recorded
  assertion snapshot (such as a `runner_error` record) is carried unscored
  with its original status and a `regrade_reason`, and is not sent to a
  grader; a run whose original grading failed but has both is regraded.
- Missing `benchmark.json`, no regradable run, an unknown or unavailable
  grader provider, or invalid bounds exit non-zero with no launch and no
  regrade directory. A Codex grader is then probed with a grader-shaped
  invocation only; the report goes to `regrade-<N>/preflight.json`, and a
  failed probe exits 2 with no suite-cell grader call.
- Everything is written under a new `<iteration-dir>/regrade-<N>/` (N one above
  the highest existing), mirroring the source cell layout: per cell
  `grading.json`, `outputs/grader_output.txt`, the provider's own files, and a
  `run.json` with the status, grader invocation, failure, `source_status`, and
  `source_run_dir`; carried runs get only `run.json`. `benchmark.json` and
  `benchmark.md` keep the `run` shape. Every file of the source iteration,
  earlier regrades included, stays byte-identical.
- The regrade benchmark keeps the source's case and configuration order,
  suite coverage, source fixture status, executor metrics and evidence, and
  delivery and dependency identities, and recomputes every grading-dependent
  value. Its measurement identity is the source's measurement context with
  the grader provider and model replaced. Its `regrade` section records the
  source iteration path, the source and regrade grader providers and models,
  the source measurement identity hash, and grader agreement: per
  configuration, how many assertions agree and disagree where both the source
  and the regrade run were scored, and each disagreement with its eval id,
  configuration, run number, assertion text, and both verdicts and evidence.
  Unscored runs on either side are left out.
- A regrade is diagnostic. `benchmark.md` says so, the source iteration
  remains the official result and its aggregate never changes, and
  `report <regrade-dir>` re-renders the regrade. Disagreement between two
  graders does not by itself separate grader effects from a grader's own
  run-to-run variation, and a regrade sees only what the recorded prompt
  carried, so evidence added to grader prompts later is absent from older
  runs.

## Result Verification And Reporting

These rules detail the `SKILL.md` Result Closure steps.

- A finished run is not a clean result. Stop to verify on `REVIEW REQUIRED`,
  `error_run_count > 0`, any `grader_unparseable`, `grader_failed`,
  `executor_failed`, or timeout status, any scored-0% or
  candidate-below-baseline cell, or a dirty source fixture. A partial
  selection is `REVIEW REQUIRED` by construction.
- A flagged cell's recorded outputs are `outputs/output.txt` and
  `outputs/grader_output.txt`. For a regrade cell, the executor output lives
  in the source cell named by its `source_run_dir`, and the regrade cell
  holds `outputs/grader_output.txt`, `grading.json`, and `run.json`. Never
  report a grader- or runner-side failure as a skill score: fix the cause and
  rerun, or report the cell as an excluded infrastructure failure with the
  reason.
- For each changed completion or permission decision, check a representative
  recorded outcome from each available configuration against the request and
  applicable protections, even with zero warnings or perfect grades. When a
  predicate splits configurations, compare a passing and failing record side
  by side, including splits where only the baseline fails. Reuse observations
  without another run and state what missing evidence leaves unproven.
  Resolve contradictions through the quality workflow before freezing.
  Apply the same comparison to new discrepancies at closure. Preserve
  official scores.
- If a semantically compliant answer failed for lacking a preferred phrase,
  or a candidate failed where the baseline passed only on vocabulary or tense,
  record a lexical false negative or a paired grader inconsistency, keep the
  official aggregate unchanged, and route the assertion repair to the quality
  owner instead of adding the phrase to the skill.
- In the report, say when any cell was excluded or re-graded and give the
  corrected reading.
- Explaining a partial selection does not make it full-suite proof. A rate
  across a changed prompt, assertion, fixture, or skill source is not
  like-for-like, whether or not `report --compare` produced it; treat the
  earlier number as a non-comparator.
