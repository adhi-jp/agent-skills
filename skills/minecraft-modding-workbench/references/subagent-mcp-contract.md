# Subagent MCP Contract

Use this as a handoff checklist when delegating Minecraft modding investigation,
implementation, or review to another agent.

## Required Context

Provide:

- workspace root as `projectPath`
- loader(s)
- Minecraft version
- mapping namespace
- Java version
- changed modules or files
- the Minecraft `result.artifact.artifactId` and `mappingApplied` returned by
  an MCP lookup you ran before delegating, or a statement that MCP was
  unavailable in the parent task
- relevant reference files to read

## Tool Contract

Tell the subagent:

- Call the one catalog `minecraft-modding` tool that answers each fact when
  available, preferring a read-only one.
- Always pass `projectPath` for workspace-aware facts: inside a `workspace` or
  `dependency` target on lookup tools, top-level on the validators.
- Reuse the `artifactId` from Required Context as
  `target: { "kind": "artifact", "artifactId": ... }` for Minecraft source,
  member, search, and class-find reads (`source-read`, `member-list`,
  `source-search`, `class-find`); `class-find` takes no `mapping` with that
  target. Keep a `workspace` target for facts that need workspace resolution.
- If `ERR_INVALID_INPUT` occurs, correct the payload once from
  `error.fieldErrors[]`, reading `mcp-recipes.md` when needed, and retry the
  same tool.
- If a worker restart, timeout, or transport failure occurs, retry once with a
  narrower payload of the same tool, then fall back.
- If a validator restarts once, do not loop it, even when the restart reply
  offers the same call in `meta.nextActions`. Use `validator-fallbacks.md`.
- For dependency API facts, use `dependency-jars.md`.

In the handoff, and in any plan or contract you tell the subagent to read, give
MCP targets for Minecraft and dependency facts, not jar paths. Name a local jar
only for a fact MCP could not answer, under `dependency-jars.md` or
`mcp-unavailable-fallback.md`. Never point the subagent at the MCP server's
cache directories.

## Required Output

Ask for facts in this shape:

```text
Verified by MCP:
- ...

Verified by workspace/source jar fallback:
- ...

Runtime/user-observed:
- ...

Unverified:
- ...
```

If the subagent falls back, it must say `MCP not authoritative for this fact` for
each fallback-derived API or descriptor claim.

## Review Context Template

When handing Minecraft code to a review workflow, include:

- loader split and changed modules
- mapping namespace and Minecraft version
- Mixin target owner/name/descriptor
- access widener or transformer namespace
- client/server boundary concerns
- resource codec or registry load risks
- runtime-only behavior that compile/tests do not exercise
- manual verification gaps
