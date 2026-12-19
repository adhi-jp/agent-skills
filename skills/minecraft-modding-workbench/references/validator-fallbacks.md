# Validator Fallbacks

Use this file when MCP validators are unavailable, restart, timeout, are too
old for the requested validation task, refuse for runtime-jar context, or
return an approximate verdict.

## General Rule

Do not loop a failing validator. After one restart or transport failure, record
the validator as unavailable for the current task and perform the matching
manual checks; a restart reply that offers the same call in `meta.nextActions`
does not change that. Treat `ERR_TOOL_TIMEOUT` (`project-validate`, or
`mixin-validate` with `discover: true`) the same way for the timed-out fact after
reading `meta.timeout.phase`, `retryRecommendation`, and `workerRestartInitiated`;
narrow or split the request if another MCP validation attempt is still useful,
and do not infer worker replacement completion from `workerRestartInitiated`.

Validator output defaults to `detail: "summary"`. Missing per-result
`resolvedMembers`, `toolHealth`, or resolution trace in that default shape is
not validator absence. When exact per-result detail matters, retry once before
using these manual checks: `mixin-validate` `detail: "standard"` explains each
issue and collects the resolution trace in each source's `provenance`, and
`detail: "full"` also returns per-result `resolvedMembers` and `toolHealth`;
`project-validate` `detail: "standard"` adds each file's `issues`.
`access-validate` takes no `detail`: each failed entry carries its `issue` and
any `suggestions` at every call, and it offers no per-issue lookups.

`access-validate` refuses to judge entries against a different loader's
runtime jar. `ERR_CONTEXT_UNRESOLVED` whose `error.hints` say to point the
server's `GRADLE_USER_HOME` at the Gradle home holding the workspace's own
loader runtime jars is a context problem, not a defect in the AW/AT entries: do
not edit entries for it. Fix the server's `GRADLE_USER_HOME` (or generate those
runtime jars) and re-run once, or run the matching manual checks below.
`project-validate` reports that refusal as an `error` item, not an `invalid`
one, with its message in `errors`, so read the item before blaming the entries.
A verdict checked against a different Minecraft version of the same loader
carries a `version-mismatch` warning in `meta.warnings` at every `detail`,
with its reasons, and is at best `partial`, on `access-validate` and on the
`project-validate` item alike. Report it as approximate, not as exact
validation for the requested version. The structured fields (`approximate`,
`approximationReasons`, `summary`, `provenance`) sit on `access-validate`'s
`result.validation`, and on `result.project.items[]` only at `detail: "full"`;
runtime provenance (`requestedVersion`, `versionApproximated`, `servedLoader`,
`expectedLoader`, `loaderMismatch`) describes the jar actually served.

## Mixin Fallback

Record these facts before editing:

- target owner FQN
- method or field name
- JVM descriptor
- mapping namespace
- side: common, client, or server
- target Minecraft version
- mixin config path and array (`mixins`, `client`, or `server`)

Manual checks:

- Prefer `mixin-verify-target` for a single owner/member existence and accessor/invoker probe when the MCP tool is available and has not timed out for this fact.
- Read the target class source or bytecode for the same Minecraft version.
- Confirm the method or field exists with the recorded descriptor.
- Treat `didYouMean[]` candidates from class lookup as hints; verify the selected owner before editing.
- Confirm injection point ownership and call descriptor for `@At`.
- Prefer accessor or invoker Mixins when access is the only goal.
- Keep client-only targets out of server-reachable mixin arrays.
- Run the narrowest compile task, then the root build when module wiring changed.
- Use a runtime launch or GameTest when the failure would only appear at mixin
  apply time.

## Access Widener Fallback

- Confirm the file path declared in `fabric.mod.json`.
- Confirm the header namespace matches the names used by the entries.
- Confirm the target owner, member name, and descriptor from same-version source
  or bytecode.
- Check that common resources are visible to the runtime source set using the
  access widener.
- Run compile and the relevant Fabric run or GameTest task when access is only
  exercised at runtime.

## Access Transformer Fallback

- Confirm the file is declared in `META-INF/neoforge.mods.toml` or the
  workspace's equivalent metadata.
- Confirm the entries' namespace, the `access-validate` `mapping`: usually
  `mojang` on modern NeoForge, `srg` on legacy Forge projects.
- Confirm target owner, field, method, and descriptor from same-version source or
  bytecode.
- Re-run compile after editing entries, then launch or test the path that
  requires transformed access.

## Project Summary Fallback

Read:

- `gradle.properties`
- root and module build files
- `settings.gradle`
- loader metadata files
- mixin configs
- access widener and access transformer declarations
- run configuration names or documented Gradle tasks

Run narrow checks first:

```text
./gradlew :common:compileJava
./gradlew :common:test
./gradlew build
```

Use the actual module names from the workspace. Do not report validator success
when only these fallback checks ran.
