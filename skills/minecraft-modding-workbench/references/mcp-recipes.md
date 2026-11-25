# MCP Recipes

## Table of Contents

1. [When to Read This](#when-to-read-this)
2. [Shared Defaults](#shared-defaults)
3. [Common Error Shapes](#common-error-shapes)
4. [Strict Input Recovery](#strict-input-recovery)
5. [MCP Unavailable Fallback](#mcp-unavailable-fallback)
6. [Resolve and List](#resolve-and-list)
7. [Class Lookup and Source](#class-lookup-and-source)
8. [Search](#search)
9. [Symbols and Mappings](#symbols-and-mappings)
10. [Comparisons and Registries](#comparisons-and-registries)
11. [Mod Jars](#mod-jars)
12. [Validation](#validation)
13. [NBT Helpers](#nbt-helpers)
14. [Cache and Metrics](#cache-and-metrics)
15. [Recovery Moves](#recovery-moves)

## When to Read This

Read this file when you already know which catalog tool answers the fact, but you want a payload shape that validates on the MCP surface these recipes target, the reply fields to read, or the recovery for an error.

This file uses the `minecraft-modding` MCP's canonical hyphenated tool names, such as `source-read`, `project-validate`, and `nbt-decode`.

Some hosts expose the same tools through transformed callable names, such as snake_case function names. When making a tool call, use the callable name shown by the current tool schema. Do not rewrite this document's canonical names or payload examples just because one host uses a transformed function identifier.

Each JSON payload below is the tool's complete `arguments` object. These are starting points, not mandatory templates. Keep the first pass small and expand only when the reply's status, `meta.truncation`, or `meta.nextActions` says you need more.

## Shared Defaults

- Call the one catalog tool that answers the fact, and prefer a read-only one. For a shortlist that shares one target, send one call with a `classes` list (`source-read`, `source-export`, `member-list`) or a `symbols` list (`symbol-check`, `symbol-map`) of 1–50 entries instead of repeated single calls; each entry comes back as an item with its own `status`, and `counts` totals them. Keep dependent discovery chains sequential.
- `target` says where to look: `{ "kind": "artifact", "artifactId" }`, `{ "kind": "version", "version", "projectPath"?, "scope"? }`, `{ "kind": "jar", "jarPath" }`, `{ "kind": "coordinate", "coordinate" }`, `{ "kind": "workspace", "projectPath", "scope"? }`, or `{ "kind": "dependency", "group", "name" }` with `dependencyVersion` or `projectPath`. A field the kind does not take is rejected. `artifact-resolve` and `mixin-verify-target` take no `artifact` kind, and `symbol-check` and `symbol-map` take only `version` and `workspace`, neither with `scope`: `symbol-check` takes `{ "kind": "version", "version" }` with no optional field, and `symbol-map` takes `projectPath` on a `version` target, where it also needs `toMapping`. Only `project-validate`, `mixin-validate`, and `access-validate` take a top-level `projectPath`.
- Reuse a resolved artifact as `target: { "kind": "artifact", "artifactId": "<artifactId>" }`, copying `result.artifact.artifactId` from an earlier reply; ids are opaque, content-derived handles, so never build one from a mapping or version name. The resolution options `sourcePriority`, `gradleUserHome`, `preferProjectVersion`, and `strictVersion` are `artifact-resolve` inputs only: resolve with them first, then reuse the `artifactId`. `allowDecompile` is also a `source-read` and `source-export` input, and an `artifactId` does not keep it, so repeat it on every call that needs it.
- `mapping` names the namespace of the names a call sends and gets back. `symbol-check`, `symbol-map`, `class-mappings`, `symbol-trace`, `class-diff`, `access-validate`, and `mixin-verify-target` require it, and `symbol-map` with a `version` target also requires `toMapping`. Where it is optional, read the namespace the reply used from `result.artifact.mappingApplied` (or an item's own `mappingApplied`) instead of assuming a default.
- Only eight tools take `detail`: `artifact-resolve`, `symbol-map`, `version-compare`, `mixin-validate`, and `project-validate` default to `summary`, `member-list` and `source-search` to `standard`, and `class-diff` to `full`. Every other tool rejects it as an unknown key. Optional blocks come from `with*` flags (`withProvenance`, `withDescriptors`, `withAnnotations`, `withClasses`, `withData`, `withLibraries`, `withTimeline`) on the tools whose recipes show them.
- `class-mappings`, `registry-read`, `mod-remap`, `project-validate`, `mixin-validate`, and `access-validate` take `version` at the top level, and `symbol-trace`, `version-compare`, and `class-diff` take `fromVersion` and `toVersion`; `access-validate` requires `version` even when you also pass `projectPath`.
- A `limit` above a tool's maximum fails validation instead of being lowered; stay within the ranges the recipes give.
- Treat `didYouMean[]` on a failed item's `error` as candidate hints that require verification, not as proof that a candidate exists or is the right migration.
- Prefer workspace-aware targets when a real mod workspace exists.
- If the reply already answers the question, stop there instead of drilling down by default.
- Parallelize only independent read-only discovery calls after loader, version, mapping, and `projectPath` are known. `symbol-trace`, `version-compare`, `class-diff`, and `registry-read` are heavy: the server runs one at a time and keeps up to 32 more waiting, and a call beyond that fails with `ERR_LIMIT_EXCEEDED`, so sending them in parallel saves no time. The server also runs one Java process at a time, so a second first-time decompile, remap, or registry generation waits for the first and takes about as long as both together; its own timeout counts from its own start.
- Four tools change state. `source-export` writes files at once, with no preview, and `artifact-index` can rebuild an artifact's cached index (when it is missing or stale, or current with `force: true`; `result.artifact.reindexed` says whether it did); `mod-remap` and `cache-manage` with `action: "delete"` only preview until `apply: true`. Read-only work uses none of them for effect. Preview before apply, and keep these calls serial with any other call that reads the same artifact, jar, or cache.
- A validator that restarts once is not retried, even when the restart reply offers the same call in `meta.nextActions` ([Worker restart on a validator](#worker-restart-on-a-validator-stop-the-loop)). Any other worker restart, timeout, or transport failure gets one narrower retry of the same tool. If that fails, stop using that tool for the current task and record fallback evidence.
- Do not retry identical calls with `retryClass: "server"`; record the MCP server fault and use the relevant fallback path for the current fact.

## Common Error Shapes

Catalog replies are `{ result, meta }` on success and `{ error, meta }` on failure, and the recovery calls a reply suggests sit in `meta.nextActions`. Treat the exact field names below as representative of the current MCP surface, not as a promise that every failure uses the same envelope forever. An invalid payload is covered under [Strict Input Recovery](#strict-input-recovery).

### Missing file or bad local path: fix the path before changing tools

Observed shape (`mod-remap`):

```jsonc
{
  "error": {
    "code": "ERR_JAR_NOT_FOUND",
    "detail": "Input JAR not found: /does/not/exist.jar",
    "retryClass": "permanent"
  }
}
```

What to do:

- `mod-remap` reports a missing `jarPath` as `ERR_JAR_NOT_FOUND`. `mod-inspect` and `mod-search` report a path that is not an existing `.jar` file as `ERR_INVALID_INPUT`, and `access-validate` an unreadable `path` the same way; that `ERR_INVALID_INPUT` is a path problem, not a payload shape to rework.
- Re-check `projectPath`, `jarPath`, or source file paths from the workspace.
- If the file truly does not exist, say so clearly and continue with the files that are actually present.

### `not_found`: a lookup result, not a transport error

Observed shape (`symbol-check` with a Yarn method name sent as `mapping: "mojang"`):

```jsonc
{
  "result": {
    "items": [
      {
        "symbol": { "kind": "method", "className": "net.minecraft.world.item.Item", "memberName": "useOnBlock" },
        "status": "not_found",
        "candidateCount": 0
      }
    ],
    "counts": { "total": 1, "ok": 0, "not_found": 1, "ambiguous": 0, "unavailable": 0, "invalid": 0, "error": 0 },
    "version": "1.21.1",
    "mapping": "mojang"
  },
  "meta": { "requestId": "…", "tool": "symbol-check", "durationMs": 12 }
}
```

What to do:

- Read the status where the tool reports it: `result.status` (`class-find`, `source-search`, `symbol-trace`), its primary block (`result.diff.status`, `result.comparison.status`, `result.validation.status`, `result.project.status`, `result.verdict.status`, `result.cache.status`), or `items[].status` with `counts` (`source-read`, `source-export`, `member-list`, `symbol-check`, `symbol-map`). A tool that reports no status answers with the reply itself.
- Treat `not_found` as a lookup result that the symbol, class, or mapping path was not found in the requested version, namespace, and owner, not yet as proof of absence.
- Read `meta.warnings` before concluding: an exact method mapping's `not_found` names other declaring classes only when other classes declare that name and descriptor, and a mapping-index budget stop can leave the answer incomplete (see `mcp-guardrails.md`). A `not_found` without either warning still needs the checks below.
- Double-check the namespace, version, owner FQN (the declaring class for exact method mappings), and descriptor before concluding the feature is unavailable.
- If it is still `not_found`, say so explicitly and propose the closest verified alternative.

### Tool unavailable, timeout, or stale data symptoms

What to do:

- If the tool call itself fails, times out, or returns obviously stale data, say that MCP could not verify the fact.
- Retry once with a narrower call to the same tool, unless a validator restarted (see the next section).
- Use `cache-manage` when the problem looks like stale cache or stale index state. A timeout on the first lookup after an MCP upgrade, or on the first resolve of a Minecraft version, is not that signal; see the failure budget in `mcp-guardrails.md`.
- Fall back to workspace files, logs, and nearby code without inventing descriptors, mappings, or registry IDs.

### Worker restart on a validator: stop the loop

What to do:

- Treat one restart (`ERR_WORKER_RESTART` with `meta.restart`) from `project-validate`, `mixin-validate`, or `access-validate` as enough evidence that the validator is not usable for this task, even when the restart reply offers the same call in `meta.nextActions`.
- Switch to `validator-fallbacks.md`.
- Do not report MCP validator success unless a validator actually returned a usable result.

### Deterministic server fault: do not retry the same call

Observed shape:

```jsonc
{
  "error": {
    "code": "ERR_INTERNAL",
    "detail": "Unexpected server error.",
    "retryClass": "server",
    "issueOrigin": "tool_issue"
  }
}
```

What to do:

- Treat `retryClass: "server"` like a permanent retry posture for the identical call.
- Do not spend the normal transient retry budget on the same payload.
- In a `classes` or `symbols` call, the same fault inside one entry is that item's `error`, and the other items still answer.
- Record that MCP could not verify the fact and switch to the narrow workspace, source jar, Gradle, or log fallback for the task.

## Strict Input Recovery

Catalog tools reject an unknown or misplaced key, at the top level and inside `target`, instead of ignoring it. A key recalled from an older example, from model memory, or with a typo therefore fails with `ERR_INVALID_INPUT`. That is an invalid payload on an available MCP, not unavailability or version skew; SKILL.md MCP Preflight covers those and an unknown tool name.

Observed shape (`member-list` sent with `target: { "kind": "version", "value": "1.21.1" }` and `withDescriptor: true`):

```jsonc
{
  "error": {
    "code": "ERR_INVALID_INPUT",
    "detail": "Request validation failed.",
    "retryClass": "input",
    "fieldErrors": [
      {
        "path": "target.value",
        "code": "unrecognized_keys",
        "message": "Unknown key \"value\"; target kind \"version\" takes \"version\" instead.",
        "suggestions": ["version"]
      },
      {
        "path": "withDescriptor",
        "code": "unrecognized_keys",
        "message": "Unknown key \"withDescriptor\"; did you mean \"withDescriptors\"?",
        "suggestions": ["withDescriptors"]
      }
    ],
    "hints": ["Fix the keys named in fieldErrors; unknown keys are rejected, not ignored."]
  },
  "meta": { "requestId": "…", "tool": "member-list", "durationMs": 1 }
}
```

What to do:

- Read `error.fieldErrors[]` first. `path` names the field (`target.value`, `symbols.0.descriptor`), and `suggestions` names the declared keys closest to an unknown one. Inside `target`, the earlier locator `value` is answered with the field that kind takes: `artifactId`, `version`, `jarPath`, `coordinate`, `projectPath`, or `group` and `name`.
- Correct the payload once from those entries and the recipe for that tool, then retry the same tool. Do not switch tools, guess other tool names, or route to a fallback because the first payload was invalid.
- An unknown key without `suggestions` has no near match in that object: drop it, or move it where the recipes put it (`projectPath` inside `target`, the resolution options to `artifact-resolve`, a `with*` flag only to the tool that declares it).
- If you are describing the recovery instead of running the corrected call, record MCP status and verification sources first. Payload-shape facts can be recipe-grounded, but target class, version, mapping, and workspace facts stay unverified until the corrected call returns.

When answering a stale-payload or retry-posture question, keep the response as an MCP-shape correction unless the current task already reached a real fallback condition. Give: callable schema must be inspected before corrected payloads; all four verification source labels; the `fieldErrors` entries and the corrected payload; and a brief fallback reason only when it materially affects provenance. Do not paste a full validator, loader, GameTest, source jar, or Gradle fallback playbook just because a fallback gate is named.

Do not invent an intermediate payload shape to satisfy both an older example and these recipes. Use the callable schema shown by the host and these recipes.

## MCP Unavailable Fallback

Availability and version skew follow SKILL.md MCP Preflight. When it routes to the fallback, read `mcp-unavailable-fallback.md`; a catalog `ERR_INVALID_INPUT` alone never does (see [Strict Input Recovery](#strict-input-recovery)).

Fallback facts must be labelled separately:

```text
Verified by workspace/source jar fallback:
- <claim> -- <evidence>
```

Dependency API inspection should follow `dependency-jars.md` instead of ad hoc Gradle cache searches.

## Resolve and List

### List stable versions with `version-list`

```json
{ "includeSnapshots": false, "limit": 10 }
```

`limit` counts per release type (1–200, default 20). Read `result.versions[]` (`version`, `type`, `unobfuscated`, `cached`) and `result.latest`.

### Resolve a Minecraft version with `artifact-resolve`

```json
{ "target": { "kind": "version", "version": "1.21.1" } }
```

A `version` target before 26.1 without `projectPath` is the vanilla game in Mojang names: an omitted `mapping` means `mojang` and an omitted `scope` means `vanilla`, and the first resolve remaps and decompiles the client jar before the result is cached (see the failure budget in `mcp-guardrails.md`). Read `result.artifact.artifactId`, `version`, and `mappingApplied`. `versionApproximated: true` with a `version-mismatch` warning means another version's sources were served: it is not an exact answer, and `strictVersion: true` makes the call fail instead.

### Resolve through the project's Loom cache with `artifact-resolve`

```json
{
  "target": { "kind": "version", "version": "1.21.1", "projectPath": "/path/to/mod" },
  "mapping": "mojang"
}
```

With `projectPath`, an omitted `mapping` means `obfuscated` and no Loom cache is searched, so pass `mapping: "mojang"` to read the project's Loom cache sources. Without `projectPath`, `target.scope: "merged"` also searches the Gradle Loom caches for Mojang-named sources instead of remapping the game jar; such sources can be incomplete.

### Resolve a jar or coordinate with `artifact-resolve`

```json
{ "target": { "kind": "jar", "jarPath": "/path/to/mod.jar" } }
```

A Maven coordinate uses `target: { "kind": "coordinate", "coordinate": "<group>:<artifact>:<version>" }`. `artifact-resolve` takes no `artifact` kind: an `artifactId` from an earlier reply needs no second resolve, so pass it straight to the tool that reads it.

### List artifact files with `file-list`

```json
{
  "target": { "kind": "artifact", "artifactId": "<artifactId from result.artifact.artifactId>" },
  "prefix": "net/minecraft/world/item/",
  "limit": 200
}
```

`limit` is 1–2000 (default 200). Page with `meta.pagination.nextCursor` as `cursor`; `meta.nextActions` also holds the call for the next page.

### Read one artifact file with `file-read`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "filePath": "net/minecraft/world/item/Item.java",
  "maxBytes": 65536
}
```

`file-read` can read exact entries directly from a backing jar when the source index has no row. Treat `deliveryMode: "jar-read-through"` as exact jar evidence. A `maxBytes` cut is reported as `meta.truncation` on `content`. `dependency-jars.md` covers which entries it serves, size and binary handling, and what a miss reports.

## Class Lookup and Source

### Find a class by name with `class-find`

```json
{
  "target": { "kind": "workspace", "projectPath": "/path/to/mod" },
  "className": "MinecraftServer"
}
```

`result.status` is `ok` for one class, `ambiguous` for several (even when `limit` returns one), or `not_found`. A nested class comes back by its binary name (`a.b.Outer$Inner`) with `nested` and `enclosingClass`, and the source and member tools accept that name. When an artifact's sources omit `net.minecraft`, a class confirmed in the binary jar returns `binaryOnly: true` with a `binary-fallback` warning: it exists, but this artifact has no source file for it. `class-find` takes no `mapping` with an `artifact` target, whose namespace is fixed.

### Read class source through the workspace with `source-read`

```json
{
  "target": { "kind": "workspace", "projectPath": "/path/to/mod" },
  "classes": ["net.minecraft.server.MinecraftServer"],
  "mapping": "mojang",
  "maxLines": 120
}
```

`mode` is `metadata` (a member outline), `snippet` (a line window, 200 lines unless `startLine`, `endLine`, or `maxLines` is set), or `full`. Without `mode`, any of those window fields means `snippet` and none means `metadata`; `metadata` with a window field fails. `startLine` and `endLine` take exactly one class. A cut is reported in `meta.truncation` (`items[<i>].sourceText`, limited by `maxLines` or `maxChars`), and `meta.nextActions` holds the `source-read` call that continues from the next line. The `metadata` outline stops at 40,000 characters unless `maxChars` is set, and a cut outline also offers `member-list` for that class.

### Read several classes from one artifact with `source-read`

```json
{
  "target": { "kind": "artifact", "artifactId": "<artifactId from result.artifact.artifactId>" },
  "classes": ["net.minecraft.world.item.Item", "net.minecraft.world.item.BlockItem"]
}
```

Without a window field this returns each class's `metadata` outline. Read `items[].status` and `counts`: a missing class is a `not_found` item whose `error` can carry `didYouMean[]`, `meta.nextActions` offers `class-find` for it, and the other classes still answer.

### Read a dependency class with `source-read`

```json
{
  "target": { "kind": "dependency", "group": "net.fabricmc.fabric-api", "name": "fabric-api", "projectPath": "/path/to/mod" },
  "classes": ["net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents"]
}
```

With only `projectPath`, the dependency version is read from the project's Gradle files; an explicit `dependencyVersion` wins. `dependency-jars.md` covers dependency lookups in full.

### List class members with `member-list`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "classes": ["net.minecraft.world.entity.player.Player"],
  "memberPattern": "tick",
  "withDescriptors": true
}
```

`member-list` reads bytecode. `access` defaults to `public` (`all` adds private and protected members), and `limit` to 150 members per class. A longer list is reported as `meta.truncation` on `items[<i>].members` with the next-page call in `meta.nextActions`; with one class, `meta.pagination.nextCursor` can also be passed back as `cursor`. Read the shared owner from `members.ownerFqn` and fall back to a member's own `ownerFqn` only when inherited members expose several owners; derive modifiers from `javaSignature`. Constructors and methods carry `jvmDescriptor` at the default `detail: "standard"`; fields carry it only with `withDescriptors`, and runtime-visible annotations come only with `withAnnotations`. An item is `partial` when names come from decompiled source only, and `unavailable` when the bytecode could not be read.

### Export class source to files with `source-export`

```json
{
  "target": { "kind": "artifact", "artifactId": "<artifactId from result.artifact.artifactId>" },
  "classes": ["net.minecraft.world.item.Item"],
  "outputDir": "/path/to/scratch/exported-sources"
}
```

`source-export` writes immediately, with no preview: each class goes to `<outputDir>/<package path>/<Class>.java`, creating directories and overwriting an existing file, and a nested class writes its top-level class's file. A relative `outputDir` resolves against the server's working directory, so pass an absolute one. To read source, use `source-read`; export only when files are the deliverable, into a directory whose files may be replaced. `items[].path` names each file written.

### Nested jars, shell jars, and dependency misses

`artifact-resolve` reports a Jar-in-Jar shell jar with `qualityFlags: ["shell-jar"]`. `class-find` searches its nested `.class` inventories for simple or qualified names, and `source-read` and `member-list` redirect only when one nested jar uniquely contains a top-level class. A class bundled in several nested jars is an `ambiguous` item (`ERR_NESTED_JAR_AMBIGUOUS`) with one `artifact-resolve` call per nested jar in `meta.nextActions`: resolve the intended nested jar as its own artifact through those calls instead of guessing; `dependency-jars.md` has the recovery. A dependency or shell miss is not evidence of Minecraft obfuscation and should not trigger a `mapping: "mojang"` retry unless the artifact is a Minecraft runtime artifact.

## Search

### Search declarations through the workspace with `source-search`

```json
{
  "target": { "kind": "workspace", "projectPath": "/path/to/mod" },
  "query": "tickServer",
  "mapping": "mojang"
}
```

`intent` defaults to `symbol` (declarations by simple name, narrowed by `symbolKind`), with `text` for file contents and `path` for file paths; `match` defaults to `prefix`. `mapping` is the namespace of the query, and hits stay in the artifact's namespace, `result.artifact.mappingApplied`. `result.status` is `ok`, `not_found`, `partial`, or `unavailable` (no hit from a search that could not have found the class, such as one of a Jar-in-Jar shell). On a `workspace` target whose sources omit `net.minecraft`, a class-like query with no hit in the Minecraft namespace carries a `source-coverage-partial` warning and can come back `not_found` or `ok` with only unrelated same-name hits; confirm the class with `class-find` on the same target before calling it missing.

### Search file text with `source-search`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "query": "remainingFireTicks",
  "intent": "text",
  "packagePrefix": "net.minecraft.world.entity",
  "matchesPerFile": 3
}
```

`source-search` returns the page of hits at every `detail`; `summary` drops each match's `context`, and `full` adds each hit's `score` and `reasonCodes` and the result's `artifactContents`. A text hit is one file: `matchCount` counts its matching lines and `matches[]` lists the first `matchesPerFile` of them (default 5), each with `line` and `context`. A hit that lists fewer lines than `matchCount` is reported as `meta.truncation` `{ "field": "hits[].matches", "limitedBy": "matchesPerFile" }`; that does not make the search partial, and `limit` and paging still count files. Page with `meta.pagination.nextCursor` as `cursor`, or send the next-page call from `meta.nextActions`. `limit` is 1–200 (at most 100 with `match: "regex"`), and a larger value fails.

`status: "partial"` means the search was cut short, with or without hits: `meta.truncation` `{ "field": "hits", "limitedBy": "candidateWindow" }` says the index read only its window of candidates while more matched, and `"scanBudget"` that a full scan stopped at its byte budget. The search's warning in `meta.warnings` says how to narrow it, such as with `packagePrefix`, a `fileGlob` that starts with a literal directory, or another `queryMode` or `match`; do not read a partial page as the complete answer.

Indexed text search (`queryMode` `"auto"`, the default, or `"token"`) picks candidate files by whole words: the index splits text at every character that is not a letter or digit, `.`, `_`, and `$` included, and does not split camelCase, so a fragment from inside a longer identifier (`FireTicks` inside `remainingFireTicks`) finds no candidate file. In the default `queryMode: "auto"` of an indexed, non-regex search, such a miss stays `not_found` with a `general` info warning that names `queryMode: "literal"`, and a zero-hit query containing `.`, `_`, or `$` with no next page and a usable scope is also offered the same search with `queryMode: "literal"` in `meta.nextActions`; an explicit `queryMode: "token"` gives neither signal. Before treating any fragment miss as absence, search a whole identifier or set `queryMode: "literal"`, which checks every file for the query as a substring. `queryMode: "token"` with `match: "regex"` is rejected.

## Symbols and Mappings

The symbol tools read a version's mapping data instead of a source artifact, so they return no `result.artifact`; `symbol-check` and `symbol-map` report the `result.version` and `result.mapping` they used, and each symbol is an item with its own `status`: `ok`, `not_found`, `ambiguous`, `unavailable` (the mapping data cannot answer; a `mapping-fetch-failed` warning means its download failed and a later retry can work), `invalid`, or `error`. `memberName` is the member's simple name: the owner goes in `className` and the descriptor in `descriptor`.

### Check whether symbols exist with `symbol-check`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "mapping": "mojang",
  "symbols": [
    { "kind": "class", "className": "net.minecraft.world.item.Item" },
    { "kind": "method", "className": "net.minecraft.world.item.Item", "memberName": "useOn" }
  ]
}
```

A `workspace` target (`{ "kind": "workspace", "projectPath": "/path/to/mod" }`) reads the Minecraft version from `gradle.properties` and also reads the project's Loom tiny mappings; record the `result.version` it used. Omitted `signatureMode` looks up a method with a `descriptor` exactly and every other symbol by name; `nameMode: "fqcn"` requires qualified class names. Read each item's `match` and `candidates`, and on an unobfuscated version `unobfuscatedRuntime` and `runtimeValidated`.

### Map names between namespaces with `symbol-map`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "mapping": "mojang",
  "toMapping": "yarn",
  "symbols": [
    { "kind": "method", "className": "net.minecraft.world.entity.player.Player", "memberName": "tick", "descriptor": "()V" }
  ]
}
```

`toMapping` is the destination namespace, and each item's `match` is the symbol in it. Without `exact`, a method with a `descriptor` matches that descriptor but can come back partly translated. If an item is `unavailable` and no `mapping-fetch-failed` warning accounts for it, keep the same symbol and retry with the namespace pair the workspace actually compiles against, or list the class with `class-mappings`.

### Map an exact method descriptor with `symbol-map`

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "mapping": "intermediary",
  "toMapping": "yarn",
  "exact": true,
  "symbols": [
    {
      "kind": "method",
      "className": "net.minecraft.class_1937",
      "memberName": "method_8320",
      "descriptor": "(Lnet/minecraft/class_2338;)Lnet/minecraft/class_2680;"
    }
  ]
}
```

`exact: true` maps methods strictly by owner, name, and full descriptor, and reports `unavailable` when a class in the descriptor cannot be translated; every symbol must then be a `method` with a `descriptor`. It is owner-strict, so read `mcp-guardrails.md` before treating its `not_found` as absence.

### Map to the workspace's compile names with `symbol-map`

```json
{
  "target": { "kind": "workspace", "projectPath": "/path/to/mod" },
  "mapping": "mojang",
  "symbols": [
    { "kind": "method", "className": "net.minecraft.world.entity.player.Player", "memberName": "tick", "descriptor": "()V" }
  ]
}
```

A `workspace` target without `toMapping` maps each symbol to the names the project compiles against, the namespace its `build.gradle(.kts)` declares, reported as `result.toMapping` and `result.workspace`. That lookup is strict like `exact: true`: every method needs a `descriptor` and every class a fully qualified name.

### List a class's names in every namespace with `class-mappings`

```json
{
  "version": "1.21.1",
  "className": "net.minecraft.world.entity.player.Player",
  "mapping": "mojang",
  "kinds": ["method", "field"],
  "limit": 50
}
```

`class-mappings` lists the class and its members in `obfuscated`, `mojang`, `intermediary`, and `yarn` names, 20 rows per page unless `limit` says otherwise; page with `meta.pagination.nextCursor` as `cursor`. On 26.1 and later the listing is empty with an `unobfuscated-version` warning and `result.unobfuscatedRuntime`, and for a `mojang` or `obfuscated` name `meta.nextActions` offers `member-list` instead. A class the mapping data does not hold returns no rows and a `class-not-found` warning.

### Trace a method over a bounded version range with `symbol-trace`

```json
{
  "symbol": {
    "kind": "method",
    "className": "net.minecraft.world.item.Item",
    "memberName": "useOn",
    "descriptor": "(Lnet/minecraft/world/item/context/UseOnContext;)Lnet/minecraft/world/InteractionResult;"
  },
  "mapping": "mojang",
  "fromVersion": "1.20.6",
  "toVersion": "1.21.1",
  "maxVersions": 20,
  "includeSnapshots": false,
  "withTimeline": false
}
```

`symbol-trace` traces one method. Always bound the range you intend: without `fromVersion` it starts at the oldest listed version and scans up to `maxVersions` (default 120, newest kept). Read `result.status` (`ok`, `not_found`, `unavailable`) and `result.lifecycle.presence`; a cut range is reported as `meta.truncation` on `lifecycle.range` with a warning naming the effective `fromVersion`. `withTimeline: true` adds one entry per scanned version.

## Comparisons and Registries

### Get a migration overview between two versions with `version-compare`

```json
{
  "fromVersion": "1.20.6",
  "toVersion": "1.21.1",
  "packageFilter": "net.minecraft.world.item"
}
```

The default `detail: "summary"` returns counts only, and `meta.nextActions` offers the same call at the lowest level that adds a non-empty list: `"standard"` adds class names (each list cut at `limit`, default 500, and reported in `meta.truncation`; narrow with `packageFilter`), `"full"` also registry entries. `withLibraries: true` adds the library delta. Read `result.comparison.status` before using the lists: `partial` means the class lists were compared in obfuscated names (a `class-lists-not-comparable` warning says the counts do not line up the same classes), or that the registry or library comparison was left out with a warning naming why; `not_found` means the named `registry` exists in neither version.

### Diff a single class across versions with `class-diff`

```json
{
  "className": "net.minecraft.server.MinecraftServer",
  "fromVersion": "1.20.6",
  "toVersion": "1.21.1",
  "mapping": "mojang"
}
```

`mapping` is required, as the namespace of `className` and of the members returned; a name sent in the wrong namespace reads as missing in both versions, and the tool takes no `sourcePriority`. The default `detail: "full"` gives the member deltas with before and after values, `"standard"` the deltas only, and `"summary"` the counts. Read `result.diff.status` (`ok` also for an added or removed class, `not_found` for `classChange: "absent_in_both"`, `unavailable` when a version's mapping data could not be loaded) and `diff.mappingApplied`.

### List registries with counts only with `registry-read`

`registry-read` runs the server data generator to return structured registry content for one vanilla Minecraft version. Use when you need the vanilla-version ID list (blocks, items, biomes, feature keys, …) rather than a best-effort grep across sources. The tool takes `version`, `registry`, `withData`, and `limit` only — it does not see `projectPath`, loader, mods, dependency jars, or datapacks, so absence from its output is not evidence that a modded, dependency-provided, or datapack-defined entry is missing. For modded content, check workspace registration code, generated resources, dependency metadata, and loader/datagen output instead.

```json
{ "version": "1.21.1" }
```

### Fetch entries for a single registry with `registry-read`

```json
{
  "version": "1.21.1",
  "registry": "block",
  "withData": true,
  "limit": 500
}
```

Without `withData`, a registry reports its name and `entryCount` only. `limit` caps the entries per registry, and `entryCount` stays the full count; a cut list is reported as `meta.truncation` `{ "field": "registries[<i>].entries", "limitedBy": "limit" }`, so do not conclude an ID is absent from it. Use `registry: "minecraft:worldgen/biome"` or other fully qualified registry IDs when the short name is ambiguous. An unknown registry fails with `ERR_SOURCE_NOT_FOUND`, and `meta.nextActions` holds the call that lists the registry names; a tag is a data file, read with `file-read` as `data/<namespace>/tags/<registry>/<name>.json`. The first read of a version downloads its server jar and runs the generator (it needs `java`); later calls for the same version read from cache.

## Mod Jars

### Summarize a mod JAR first with `mod-inspect`

```json
{ "jarPath": "/path/to/mod.jar" }
```

`result.mod` carries `loader`, `jarKind`, `modId`, `entrypoints`, `mixinConfigs`, `accessWidener`, `dependencies`, and `nestedJars`; nothing is decompiled. `withClasses: true` adds the entry path of every `.class` entry with `/` as `.`, including `module-info`, `package-info`, and `META-INF.versions.<n>.…` copies; only the ordinary class names among them are valid for `source-read` and `member-list` with a `jar` target.

### Search decompiled mod source with `mod-search`

```json
{
  "jarPath": "/path/to/mod.jar",
  "query": "onPlayerTick",
  "searchType": "method",
  "limit": 20
}
```

`query` is a regular expression, or literal text when it is not a valid one. A sources jar is searched directly; any other jar is decompiled once first (it needs `java`). There is no cursor: a stop at `limit` (at most 200) is reported as `meta.truncation` on `hits`, so narrow `query` or `searchType`, or raise `limit`.

### Load one decompiled class with `source-read`

```json
{
  "target": { "kind": "jar", "jarPath": "/path/to/mod.jar" },
  "classes": ["com.example.mymod.mixin.PlayerMixin"],
  "maxLines": 120
}
```

### Read mod class members without decompiling with `member-list`

```json
{
  "target": { "kind": "jar", "jarPath": "/path/to/mod.jar" },
  "classes": ["com.example.mymod.mixin.PlayerMixin"],
  "access": "all",
  "detail": "summary"
}
```

`member-list` reads constructors, fields, and methods directly from bytecode; `access: "all"` adds private and protected members, and the modifiers are part of each `javaSignature`. Prefer it over `source-read` when you only need signatures from a mod jar.

### Preview a remap without mutating the JAR with `mod-remap`

```json
{
  "jarPath": "/path/to/mod.jar",
  "toMapping": "mojang"
}
```

Without `apply`, `mod-remap` previews: it reads the jar's metadata, writes and downloads nothing, and reports `remap.outputJar` and `outputExists`. `meta.nextActions` holds the same call with `apply: true`; when the mod names no Minecraft version, that entry is `template: true` with `"version": "<minecraft-version>"`, which you fill from workspace evidence first. Send it only after the preview is what you expected: apply runs Java, downloads mappings, and writes `outputJar`, replacing a file already there; it never writes over the input jar. Only Fabric and Quilt jars remap.

Start with `mod-inspect`. Use `mod-search`, `source-read`, `member-list`, or `mod-remap` only after metadata tells you the jar is the right target.

## Validation

`project-validate`, and `mixin-validate` with `discover: true`, are long-running: each call runs alone under the server's deadline (120 seconds by default, queue time included), up to two more wait, and a further one fails with `ERR_LIMIT_EXCEEDED` (`meta.queue`). `access-validate` and `mixin-validate` with `source`, `paths`, or `configPaths` have no deadline and run beside other calls. A long-running call that times out returns `ERR_TOOL_TIMEOUT`: inspect `meta.timeout.phase`, `retryRecommendation`, and `workerRestartInitiated`. The reply may offer the same call in `meta.nextActions`; split or narrow the validation instead (one config through `mixin-validate` `configPaths`, one file through `access-validate`), or switch to `validator-fallbacks.md` for that fact. Do not report validator success from a timeout or infer replacement completion from `workerRestartInitiated`.

### Verify one mixin target member with `mixin-verify-target`

Use this for a single owner/member probe before writing or repairing a Mixin `@Shadow`, `@Accessor`, or `@Invoker`. It verifies existence and access advice from bytecode without requiring a whole source/config validation. Use `project-validate` or `mixin-validate` when you need config discovery, injection-point validation, side checks, or batch project health.

```json
{
  "target": { "kind": "version", "version": "1.21.1" },
  "className": "net.minecraft.world.entity.LivingEntity",
  "kind": "method",
  "memberName": "tick",
  "descriptor": "()V",
  "mapping": "mojang"
}
```

`autoRemap` defaults to `true`: when the resolved artifact's namespace (`result.artifact.mappingApplied`) differs from `mapping`, the class and member names are translated into it, and a warning reports the translation. A name that cannot be translated fails with `ERR_NAMESPACE_MISMATCH`, never a `not_found` verdict, and so does any namespace difference with `autoRemap: false`. Read `result.verdict.status`: `ok` (one match, with `advice`), `ambiguous` (overloads; the `template: true` next action takes one of `verdict.matches[].descriptor` as its `"<descriptor>"`), or `not_found` (`candidates` show why it missed). A class the jar lacks fails with `ERR_CLASS_NOT_FOUND` and a `class-find` next action. If the probe says an accessor or invoker shape is needed, still verify the mixin member name and descriptor against the workspace's mapping namespace before editing.

### Summarize a workspace's Mixin, access widener, and access transformer health with `project-validate`

```json
{
  "projectPath": "/path/to/mod",
  "discover": ["mixins", "access-wideners", "access-transformers"]
}
```

`discover` defaults to `["mixins", "access-wideners"]`: add `"access-transformers"` on Forge and NeoForge workspaces, and drop `"access-wideners"` on NeoForge-only ones. An omitted `version` is read from `gradle.properties` and an omitted `mapping` from the build scripts, each with an info warning. When a needed one cannot be read, the call is `blocked`, validates nothing, and offers one `template: true` call in `meta.nextActions`; fill its `"<minecraft-version>"` or `"<mapping>"` from workspace evidence before sending it. Wideners are read in the namespace their header declares (`named`, or a header without a namespace, in the project's mapping), and transformers in the loader's (Forge `srg`, NeoForge `mojang`).

Read `result.project.status`, `counts` (`total`, `ok`, `partial`, `invalid`, `error`, `blocked`), and `items[]` (`path`, `kind`, `status`, `errors`). The call is `invalid` when any file is, else `partial` when any file is `partial` or `error`. A file that could not be validated, such as one whose runtime jar could not be resolved, is an `error` item, not an invalid one; a widener or transformer checked against another version's runtime jar is `partial` with a `version-mismatch` warning. At the default `detail: "summary"`, a reply with a file that is not `ok` offers the same call with `detail: "standard"`, which adds each file's issues.

### Validate one edited Mixin directly with `mixin-validate`

```json
{
  "paths": ["/path/to/mod/src/main/java/com/example/mymod/mixin/PlayerMixin.java"],
  "projectPath": "/path/to/mod"
}
```

Send exactly one of `source`, `paths`, `configPaths`, or `discover: true` (which needs `projectPath`). Without `projectPath`, `version` and `mapping` are required; with it, an omitted one is read from the project with an info warning (`version-from-project`, `mapping-from-project`), and one that cannot be read blocks the call with a `template: true` next action, as for `project-validate`. `scope` defaults to `vanilla`; `merged` and `loader` need `projectPath`.

Read `result.validation.status` and `items[]`, one per validated class. An item is `partial` when the check was incomplete or its only errors are uncertain (`confidence: "uncertain"`: a name could not be mapped, so the target may still exist). Use the default `detail: "summary"` for triage: it returns the issues of `partial`, `invalid`, and `error` sources and reduces an `ok` source to `{ source, status, className }`, so missing detail there is not absence. `"standard"` adds every source's detail, the reason for each issue, the resolution trace in each source's `provenance`, and the lookups that check each issue as `meta.nextActions`; `"full"` adds `resolvedMembers`, `toolHealth`, and `confidenceBreakdown`. Request the level the work needs before declaring the validator unable to provide detail.

### Validate a NeoForge Access Transformer directly with `access-validate`

```json
{
  "format": "access-transformer",
  "path": "/path/to/mod/src/main/resources/META-INF/accesstransformer.cfg",
  "version": "1.21.1",
  "mapping": "mojang",
  "projectPath": "/path/to/mod"
}
```

`access-validate` checks one file: `format` is `access-widener` or `access-transformer`, with exactly one of `content` or `path`. `version` and `mapping` are required. A widener's names are `obfuscated`, `mojang`, `intermediary`, or `yarn`, and `mapping` overrides its header, with a warning when they differ; a transformer's are `obfuscated`, `mojang`, or `srg`. Pass `mapping: "srg"` for legacy Forge projects whose AT files still use SRG identifiers; it needs a Forge runtime jar, so keep `projectPath`. `scope` defaults to `loader` with `projectPath` and to `vanilla` without it; `merged` and `loader` check a runtime jar found in the workspace and the server's `GRADLE_USER_HOME`.

Read `result.validation.status`: `invalid` when an entry definitely fails or the file is rejected, `partial` when its only failures are uncertain or it was checked against another version's runtime jar (`approximate: true` with a `version-mismatch` warning), else `ok`. A failed entry in `entries[]` carries `issue` and any `suggestions`. For a runtime-jar refusal (`ERR_CONTEXT_UNRESOLVED`) or an approximate verdict, see `validator-fallbacks.md`.

## NBT Helpers

Use this set for level.dat, extracted chunk payloads, playerdata, datapack fixture generation, and `/data` command output. These helpers operate on raw NBT payloads only — keep the typed JSON form for edits and re-encode once.

**Stop on `.mca` Anvil region files.** These helpers are not region-container aware. Feeding an `.mca` file in directly will either fail mid-workflow or, worse, treat a region's internal frame as a raw NBT body and round-trip a corrupted payload. Extract the target chunk's NBT with a region-aware tool first, edit the extracted payload with the recipes below, then repack with the same region tool. Back up the source `.mca` before any of this.

When editing live save data (level.dat, playerdata, extracted chunk payloads), copy the original binary before the first decode. Minecraft does not version these files, so a bad re-encode cannot be rolled back by the game.

### Decode a base64-encoded NBT payload with `nbt-decode`

```json
{
  "nbtBase64": "CgAAAwALRGF0YVZlcnNpb24AAA9xAA==",
  "compression": "auto"
}
```

Returns `result.typedJson`, a document `{ "rootName": string, "root": <typed node> }`, with `compressionDetected` and `inputBytes`. The root can be any typed node; Minecraft files usually decode to a compound root `{ "type": "compound", "value": { ... } }`. All re-encode and patch payloads must preserve that document — a bare `{ "type": ..., "value": ... }` node is rejected with `ERR_NBT_INVALID_TYPED_JSON`, and RFC6902 paths point into that document (`/root/...`), not `/value/...`. `compression: "auto"` detects gzip versus raw by header; force `"gzip"` or `"none"` to fail fast when the source format is known.

Every typed node is `{ "type", "value" }`. Keep these value rules when writing or patching nodes:

- `long` values and `longArray` elements are decimal strings, never JSON numbers.
- `float` / `double` non-finite values are the strings `"NaN"`, `"Infinity"`, and `"-Infinity"`.
- A `list` node also carries `elementType`, and every element's `type` must match it.

When `ERR_NBT_INVALID_TYPED_JSON` returns, read `error.fieldErrors[0].path` (an RFC 6901 pointer to the offending node, or `typedJson` for the whole document) and the expected/received types in `error.hints`, then fix that node once. If the document cannot be repaired from evidence, regenerate it with `nbt-decode` from the source payload; the `nbt-decode` call in `meta.nextActions` is a `template: true` entry whose `"<base64-encoded-nbt-payload>"` must be replaced with the real payload.

### Re-encode typed JSON into NBT with `nbt-encode`

```json
{
  "typedJson": {
    "rootName": "",
    "root": {
      "type": "compound",
      "value": {
        "DataVersion": { "type": "int", "value": 3953 }
      }
    }
  },
  "compression": "gzip"
}
```

Returns `result.nbtBase64` with `outputBytes` and `compressionApplied`; `compression` defaults to `"none"`. Pick compression to match the original source: `"gzip"` for level.dat and playerdata, `"none"` for `/data` command output and most fixture files. Round-trip (`nbt-decode` → `nbt-encode` → `nbt-decode`) against a known sample when editing live save data to confirm the document matches before writing.

### Apply small edits without a manual round-trip with `nbt-patch`

```json
{
  "typedJson": {
    "rootName": "",
    "root": {
      "type": "compound",
      "value": {
        "DataVersion": { "type": "int", "value": 3953 }
      }
    }
  },
  "patch": [
    { "op": "test", "path": "/root/value/DataVersion/value", "value": 3953 },
    { "op": "replace", "path": "/root/value/DataVersion/value", "value": 3955 },
    { "op": "add", "path": "/root/value/CustomTag", "value": { "type": "string", "value": "hello" } }
  ]
}
```

Tag edits on a compound root use paths under `/root/value/...` because the document wraps the root node under `root` and a compound keeps its tags under `value`. Whole-document pointers such as `/rootName` or `/root` are also valid, and the empty pointer `""` addresses the whole document, so `replace` with `path: ""` swaps it. `op` is `add`, `remove`, `replace`, or `test`. Keep a `test` op before destructive edits so the patch fails fast if the source schema has drifted: a failed `test`, a path that does not exist, or an edit that leaves invalid typed NBT fails the whole call with `ERR_JSON_PATCH_CONFLICT` and returns no document. The reply carries `typedJson`, `appliedOps`, `testOps`, and `changed`. Preserve `DataVersion` unless the edit is a deliberate upgrade — silently bumping it triggers Minecraft's auto-upgrade path and can rewrite adjacent fields on load.

## Cache and Metrics

### Read runtime counters with `server-metrics`

`server-metrics` takes no input; any key is rejected. Read counters and latency snapshots when cache, search, or index behaviour looks off.

```json
{}
```

Pair with `cache-manage` to decide whether to `verify`, `delete` (the next call that needs a deleted entry rebuilds it), or take no action. Do not run `server-metrics` in parallel with mutating cache actions, since the metrics count in-flight work.

### Summarize cache health with `cache-manage`

```json
{ "action": "summary" }
```

`result.cache` carries `status`, `entryCount`, `totalBytes`, and one `kinds[]` entry per cache kind with its own health; `cache.status` is `partial` when a selected entry is unhealthy.

### Verify on-disk integrity without mutating with `cache-manage`

```json
{ "action": "verify" }
```

`verify` reports `checkedEntries` and `unhealthyEntries`, and a warning names the health states found; list the unhealthy entries with `action: "list"` and `selector.status`.

### List an artifact's cache entries with `cache-manage`

```json
{
  "action": "list",
  "cacheKinds": ["artifact-index"],
  "selector": { "artifactId": "<artifactId from result.artifact.artifactId>" }
}
```

Each `cache.entries[]` item has `cacheKind`, `entryId`, `path`, `sizeBytes`, `status`, and `meta`; an `artifact-index` entry's `meta` carries `binaryJarPath` and `sourceJarPath` when the artifact has them. `limit` (default 50) and `cursor` work with `list` only.

### Preview what a delete would remove with `cache-manage`

```json
{
  "action": "delete",
  "cacheKinds": ["mapping", "decompiled-source"],
  "selector": { "olderThan": "P30D" }
}
```

`delete` requires a `selector` with at least one field, in preview and apply alike. `olderThan` is an ISO 8601 duration such as `P30D` or `PT12H` (entries last updated longer ago than that), not a date. Without `apply`, the call deletes nothing and reports the `deletedEntries` and `deletedBytes` it would delete; when it found any, `meta.nextActions` holds the same call with `apply: true`. `apply` is accepted only with `delete`.

Send `apply: true` only after the preview output is what you expected. After apply, read `meta.warnings` and the counts: a cached download the tool could not remove (for example a locked or read-only file) makes `cache.status` `partial` with a warning naming it and is not counted, while any other entry it cannot remove fails the whole call with `ERR_INTERNAL` after the entries ahead of it were removed. Keep `delete` serial with any other call that reads the same `artifactId`, `projectPath`, or `jarPath`.

## Recovery Moves

- Invalid payload on a catalog tool: correct it once from `error.fieldErrors` ([Strict Input Recovery](#strict-input-recovery)) and retry the same tool. Keep payload-shape recovery separate from target Minecraft facts; no class, API, version, mapping, or workspace fact is MCP-verified until the corrected call succeeds.
- Artifact context missing: pass the `target` kind that names it (`workspace` with `projectPath`, `version`, `jar`, `dependency`), or resolve it with `artifact-resolve` first and reuse the `artifactId`. If a `meta.nextActions` entry has `template: true`, fill every `<placeholder>` from verified facts before sending it.
- Reply correlation: catalog replies carry no separate echo of the request; correlate an ordinary tool reply with its call by `meta.requestId` and `meta.tool`, a server timeout, restart, or queue reply (which carries `meta.timeout`, `meta.restart`, or `meta.queue` instead) by the call you sent, and an item by its `className` or `symbol`.
- Workspace mapping unresolved: switch to `target: { "kind": "version", "version": "<version>" }` with an explicit `mapping` from workspace evidence (`symbol-map` also needs `toMapping`, and takes `target.projectPath` only when its Loom context matters), and state that compile mapping detection was uncertain. When a tool read them from the project, record what it used: `result.version` on the symbol tools, the `version-from-project` and `mapping-from-project` warnings on the validators.
- `ERR_WORKSPACE_VERSION_UNRESOLVED` (from a `workspace` target, including on `symbol-check` and `symbol-map`): the workspace Minecraft version could not be detected. It is `retryClass: "permanent"`, not an invalid payload, so skip the fix-once payload loop; supply an explicit version from workspace evidence, or record the version as missing.
- Lookup `not_found`: verify namespace, version, owner FQN (the declaring class for exact method mappings), and descriptor once, read `meta.warnings` and any `didYouMean[]` hints, then treat the symbol as absent only when no warning names another declaring class or an incomplete mapping index, and choose a verified alternative.
- Access transformer namespace mismatch: pass the namespace the file's names use as `access-validate` `mapping` (`mojang` on modern NeoForge, `srg` on legacy Forge projects) and re-run it before editing entries; `project-validate` infers it from the loader.
- NBT decode fails with "invalid compression" or a truncated header: retry with `compression: "auto"`, then commit to the detected format when re-encoding.
- Error envelope has `retryClass: "server"`: do not retry the identical call as transient; use fallback evidence or report the MCP server fault.
- Error envelope has `retryClass: "permanent"` or `"environment"`, or `ERR_CONTEXT_UNRESOLVED` reports `issueOrigin: "tool_issue"`: do not replay the identical call or re-send the same artifact behind a payload fix; follow the posture in `mcp-guardrails.md`.
- `project-validate` or `mixin-validate` with `discover: true` returns `ERR_TOOL_TIMEOUT`, or `ERR_LIMIT_EXCEEDED` reports a full request queue (`meta.queue`) or a full heavy-tool queue: narrow/split the request or wait for the replies already sent; do not queue more validator or heavy work or claim validation success. A size-cap `ERR_LIMIT_EXCEEDED` is different; see `mcp-unavailable-fallback.md`.
- Suspected stale MCP data: read `server-metrics`, then run `cache-manage` with `action: "verify"` before a mutating call.
- File or jar path error: fix the path or say the fixture is missing. Do not pretend the file was analyzed.
