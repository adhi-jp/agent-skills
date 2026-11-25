# MCP Guardrails

Read this reference before shaping or retrying detailed MCP calls, relying on MCP response fields, choosing a catalog tool or a multi-entry call, interpreting timeouts/server faults, or making version/mapping-sensitive recommendations.

## MCP Guardrails

- Call the one catalog tool that answers the fact, and prefer a read-only one.
  For availability and hosts that list other tools, follow SKILL.md MCP Preflight.
  - `version-list`, `artifact-resolve`, `file-list`, `file-read`: versions, artifacts, raw files.
  - `class-find`, `source-read`, `member-list`, `source-search`: classes, source, members, and source search.
  - `symbol-check`, `symbol-map`, `class-mappings`, `symbol-trace`: existence, mappings, workspace compile-time names, per-class mapping tables, lifecycle.
  - `version-compare`, `class-diff`, `registry-read`: migration, class diffs, and registry bodies (blocks, items, biomes, …) via the server data generator.
  - `project-validate`, `mixin-validate`, `access-validate`: workspace, Mixin, access widener, and Forge-style access transformer validation.
  - `mod-inspect`, `mod-search`, `mod-remap`: mod JAR metadata, search, and remap preview/apply; read a mod class with `source-read` or `member-list` and `target: { kind: "jar", jarPath }`.
  - `nbt-decode`, `nbt-encode`, `nbt-patch`: typed-JSON round-trip and RFC6902-style in-place edits for Java Edition NBT payloads.
  - `cache-manage`, `artifact-index`, `server-metrics`: stale cache or index diagnosis (`verify`, preview-then-apply deletes), index rebuilds, service counters and latency snapshots.
  - `mixin-verify-target`: one-call Mixin owner/member existence check with
    `@Shadow`, `@Accessor`, and `@Invoker` advice. `autoRemap` (default
    `true`) translates names from `mapping` when the artifact's namespace
    differs, which needs a target that resolves a Minecraft version; an
    untranslatable name fails with `ERR_NAMESPACE_MISMATCH`, not `not_found`.
- For a shortlist that shares one target, send one `source-read` or
  `member-list` call with `classes`, or one `symbol-check` or `symbol-map`
  call with `symbols` (1..50 entries), instead of repeated single calls; every
  option applies to all entries, each reports its own `items[].status`, and
  dependent discovery chains stay separate calls. These calls are read-only:
  `source-export` is the only tool that writes source files, immediately.
- Send only inputs the callable schema lists: `detail` exists on some tools
  only, other field groups are `with*` flags, and unknown keys are rejected.
- Read catalog response paths directly. A tool answers `{ result, meta }` on
  success and `{ error, meta }` on failure, with `meta.requestId` and
  `meta.tool` on both; the server's own timeout, restart, and queue replies
  carry `meta.timeout`, `meta.restart`, or `meta.queue` instead, so correlate
  those by the call you sent.
  - `status` sits where the tool's Result line puts it: `result.status`
    (`class-find`, `source-search`, `symbol-trace`), the primary block (such
    as `result.validation.status` or `result.verdict.status`), or
    `items[].status` with `counts` on the multi-entry tools. A failed item
    fails only itself, so read every item and `counts`.
  - `meta.warnings[]` are `{ code, severity, message }` objects; act on `code`.
  - `meta.nextActions[]` entries (`{ tool, params, reason?, template? }`) can
    be sent as given unless `template: true`: never replay a template
    verbatim; fill every `<placeholder>` value from verified workspace or MCP
    facts first. Error replies put their recovery calls here.
  - Pass `meta.pagination.nextCursor` as `cursor`; `meta.truncation[]`
    (`{ field, limitedBy }`) means that field was cut, not that it is absent.
- Address a lookup with one `target`; Shared Defaults in
  `references/mcp-recipes.md` lists the kinds, their fields, and which tools
  take which kinds. A field the kind does not take is rejected. Reuse
  `result.artifact.artifactId` as an `artifact` target when several calls
  should share one indexed artifact.
- Keep namespaces explicit.
  - Send `mapping` wherever a tool requires it (Shared Defaults in
    `references/mcp-recipes.md` lists them); those tools assume no
    namespace, so send the one the names are in.
  - Elsewhere an omitted `mapping` takes the artifact's namespace: read
    `result.artifact.mappingApplied`, or an item's own `mappingApplied`,
    before trusting returned names, and pass `mapping` when the namespace
    matters. `class-find` takes no `mapping` with an `artifact` target.
  - A `version` target before 26.1 without `projectPath` defaults to
    `mapping: "mojang"` and `scope: "vanilla"`; its first resolve remaps and
    decompiles the client jar (about 40 seconds, then cached), so budget for
    it and do not read it as a hang. With `projectPath`, an omitted `mapping`
    is `obfuscated`, and Loom cache sources need `mapping: "mojang"`.
  - `result.artifact.versionApproximated: true` with a `version-mismatch`
    warning means another version was served: not an exact answer.
- `member-list` pages at its 150-member default `limit`: a cut class shows in
  `meta.truncation` with its next-page call in `meta.nextActions`, and a
  one-class call sets `meta.pagination.nextCursor`. Read the shared owner from
  `members.ownerFqn` when present, derive modifiers from `javaSignature`, and
  send `withDescriptors: true` when field `jvmDescriptor` values are required
  for Mixins or access entries. It lists public members unless
  `access: "all"`, exposes annotation-type defaults as `annotationDefault`
  when bytecode carries them, and adds runtime-visible member annotations
  with `withAnnotations: true`. `detail: "summary"` drops `annotationDefault`
  and unrequested descriptors; use it only for existence/signature triage.
- A class that a source or member tool cannot find is an item with
  `status: "not_found"`; inspect its `error.didYouMean[]` candidates as hints,
  not assertions. Same-simple-name candidates often indicate a moved class;
  verify the candidate before patching imports or descriptors. Candidates that
  carry their own `artifactId`, and classes bundled in nested jars, are
  covered in `references/dependency-jars.md`.
- `class-find` returns binary names: a nested class is `a.b.Outer$Inner` with
  `nested: true` and `enclosingClass`, as `source-read`, `source-export`, and
  `member-list` accept it. It searches Jar-in-Jar shell nested `.class`
  inventories, including Fabric API umbrella jars. On an artifact whose
  sources omit `net.minecraft` (`partial-source-no-net-minecraft`), a class
  confirmed in the binary jar is `ok` with `binaryOnly: true` and a
  `binary-fallback` warning: it exists without a source file there. A
  dependency, jar, or shell miss is not evidence of Minecraft obfuscated
  names; do not retry it with another `mapping` unless the artifact is
  actually a Minecraft runtime artifact.
- `symbol-map` with `exact: true`, and a workspace target without
  `toMapping`, are owner-strict: send each method with the full owner FQN as
  `className`, `memberName`, and `descriptor`. When the queried owner does not
  itself declare the method but other classes declare that name and
  descriptor, the item is `not_found` with a warning that names those classes
  and says to use `symbol-map` with `toMapping` and without `exact` for an
  owner-agnostic lookup or to query the declaring class directly; for an
  owner without a package it also says the owner must be fully qualified.
  Mapping files carry no class hierarchy, so inheritance or relocation is a
  likely explanation to confirm, not something the warning proves. A
  `not_found` without that warning is not proof of absence either: check the
  owner FQN, descriptor, namespace, and version before concluding. At the
  default `detail: "summary"`, an exact `match` keeps `candidateCount` but
  drops a `candidates` list that only repeats it; `"standard"` or `"full"`
  keeps it. `ambiguous` carries `ambiguityReasons[]`. Read `meta.warnings`: a
  Loom mapping-index entry-budget stop means the answer may be incomplete.
- When explaining stale MCP response-shape or retry-posture notes, keep the
  answer narrow: record project profile, MCP status, and all four verification source labels; explain the reference/fallback route only when it materially affects provenance; say that callable schema must be
  inspected before sending corrected payloads; include the `member-list`
  pagination, owner, modifier, and descriptor cautions together with the target
  shape; and only name the fallback gate unless MCP has actually failed in the
  current task.
- `project-validate` and `mixin-validate` default to `detail: "summary"`.
  Missing per-result `resolvedMembers`, `toolHealth`, or resolution trace
  there is not proof that the detail does not exist; when exact validator
  detail matters, request it as `references/validator-fallbacks.md` describes.
- On unobfuscated versions, read the structured `unobfuscatedRuntime` and
  `runtimeValidated` flags on `symbol-check` and `symbol-map` items instead of
  pattern-matching warning sentences; `class-mappings` reports
  `result.unobfuscatedRuntime: true`.
- Bound `symbol-trace` scans explicitly with `fromVersion`, `toVersion`,
  `maxVersions`, `withTimeline`, and `includeSnapshots` when the task needs a
  narrow history. Its default scan keeps the newest 120 versions, so old
  implicit five-version assumptions are unsafe.
- Keep version and mapping discipline.
  - `preferProjectVersion`, `sourcePriority`, `gradleUserHome`, and
    `strictVersion` are `artifact-resolve` inputs only; resolve first and
    pass the returned `artifactId` to read with them. Use a `workspace` target
    when the project's version should apply; `symbol-check` and `symbol-map`
    report the version they used as `result.version`.
  - `access-validate` requires `version` and `mapping`; `mixin-validate`
    requires both without `projectPath`. With `projectPath`, `mixin-validate`
    and `project-validate` read an omitted value from the project with an
    info warning, and one they cannot read returns `status: "blocked"` with a
    `template: true` next action, never an assumed namespace.
  - An access widener or transformer verdict with `approximate: true` (at best
    `partial`, with a `version-mismatch` warning), or provenance with
    `versionApproximated` or `loaderMismatch`, is not exact validation for the
    requested version; `references/validator-fallbacks.md` owns the handling.
- Parallelize only independent read-only discovery calls once `projectPath`, loader, version, and mapping are known.
  - Keep dependent chains sequential.
  - `symbol-trace`, `version-compare`, `class-diff`, and `registry-read` run
    one at a time in the server's heavy-tool queue; when one fails with
    `ERR_LIMIT_EXCEEDED` because that queue is full, wait for the replies to
    the calls already sent instead of sending more.
  - The server runs one Java process at a time: a second first-time
    decompile, remap, or registry generation waits for the first, so parallel
    first reads take about as long as both in turn.
  - Do not run `cache-manage`, `artifact-index`, `mod-remap`, or other mutating calls in parallel with calls that depend on the same cache or JAR.
- If payload shape is unclear or a tool errors, read `references/mcp-recipes.md` before inventing fields or switching tools.
- Apply the MCP failure budget.
  - If a read tool fails with a worker restart, timeout, or transport error,
    retry once with a narrower payload to the same tool.
  - A client-side timeout on the first lookup after an MCP upgrade can be a
    one-time re-index of that artifact (artifactIds derive from jar content,
    and nothing bounds that first call end to end), not stale cache or an
    unavailable MCP. Do not prune the cache or declare MCP unavailable for it.
    Keep the same `target` or returned `artifactId` for the one budgeted retry,
    narrowing only the rest of the payload; the persisted index lets that retry
    skip the re-index. Do not add retries beyond the budget. The first resolve
    of a `version` target, or a Java step waiting for another, is a one-time cost too.
  - If the narrow retry fails, stop using that tool for the current task and use
    the relevant workspace, source jar, Gradle, or log fallback.
  - If `project-validate`, `mixin-validate`, or `access-validate` restarts
    once, do not loop, even when the restart reply offers the same call in
    `meta.nextActions`. Record the validator as unavailable for this task and
    run `references/validator-fallbacks.md`.
  - `ERR_TOOL_TIMEOUT` comes only from `project-validate` and from
    `mixin-validate` with `discover: true`. Read `meta.timeout.phase`,
    `retryRecommendation`, and `workerRestartInitiated`. Treat the validator
    result as unavailable for the timed-out fact, then split/narrow the
    validation (such as `mixin-validate` with `configPaths`, which has no
    server deadline) or switch to the validator fallback; the same call the
    reply offers in `meta.nextActions` is not a reason to replay it unchanged.
    Do not report success from a timeout or infer that worker replacement
    completed. If the supervisor returns `ERR_LIMIT_EXCEEDED` with
    `meta.queue` because its request queue is full, wait or narrow the
    request instead of queuing more validator work. An `ERR_LIMIT_EXCEEDED`
    whose `error.hints` name `MCP_MAX_DOWNLOAD_BYTES` is the download size cap
    instead, and nested class scanning skips an unusable Jar-in-Jar inner jar
    (oversized ones included) without an error; waiting or narrowing helps
    neither, so follow `references/mcp-unavailable-fallback.md`.
  - If `ERR_INVALID_INPUT` occurs, read `error.fieldErrors[].path` and
    `suggestions` (a `target.value` key is answered with the kind's locator,
    such as `version` or `jarPath`), correct the payload once using
    `references/mcp-recipes.md`, and retry the same tool before changing
    tools; it is not unavailability or version skew. When explaining this
    route without actually running the corrected call, record profile
    assumptions, MCP status, and verification-source labels first; target
    class, API, version, mapping, and workspace facts remain unverified until
    the corrected call succeeds.
  - If the error envelope carries `retryClass: "server"` such as
    `ERR_INTERNAL` or `ERR_DB_FAILURE`, do not retry the identical call as a
    transient failure. Record MCP as unable to verify that fact and use the
    relevant fallback path.
  - Read `error.retryClass` and `error.issueOrigin` separately on every
    failure, failed items included; `issueOrigin` (`code_issue`,
    `tool_issue`, `environment`) can differ per response for the same code. A
    synthetic `ERR_WORKER_RESTART` reply carries neither; read
    `meta.restart.retryRecommendation`. `retryClass: "permanent"` (for
    example `ERR_CLASS_NOT_FOUND` or `ERR_WORKSPACE_VERSION_UNRESOLVED`) means
    the identical call cannot succeed: change the request from verified
    evidence or record the fact as unverified, never replay it.
    `retryClass: "environment"` (`ERR_JAVA_UNAVAILABLE`,
    `ERR_DECOMPILER_UNAVAILABLE`, `ERR_DECOMPILER_FAILED`,
    `ERR_REMAPPER_UNAVAILABLE`, `ERR_REGISTRY_GENERATION_FAILED`) means a host
    capability is unavailable or failing: read the specific code and report it
    to the user instead of replaying the call.
  - `ERR_CONTEXT_UNRESOLVED` whose `error.hints` name the server's
    `GRADLE_USER_HOME` is the access widener/transformer loader-mismatch
    refusal owned by `references/validator-fallbacks.md`, not the case below.
  - `ERR_CONTEXT_UNRESOLVED` on an artifact with no binary jar can report
    `retryClass: "input"` with `issueOrigin: "tool_issue"` when the tool chose
    that artifact. Act on `issueOrigin`: do not "fix the payload" and replay the
    same artifact. Check it with `cache-manage` `action: "list"`,
    `cacheKinds: ["artifact-index"]`, and `selector: { artifactId }`, then read
    `result.cache.entries[].meta.binaryJarPath`, or target an explicit jar path.
  - If you fall back, mark facts from that path as fallback-verified, not MCP-verified.
