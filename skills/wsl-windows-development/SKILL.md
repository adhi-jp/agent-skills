---
version: 1.0.0
name: wsl-windows-development
description: >
  Use when developing, cross-compiling, packaging, running, or testing
  Windows apps from WSL. Covers interop, Windows paths, /mnt I/O, file
  watching, localhost networking, GUI sessions, file locks, upgrades,
  clean installs in Windows Sandbox, and related space use in WSL2 virtual
  disks or Windows build and temporary directories.
  WSL can be inferred from the workspace. Skip Linux-only work, routine Git
  operations, unrelated Windows settings, and agent sandbox restrictions alone.
---

# WSL Windows development

Follow the requested scope and workspace permissions. Give advice for design questions and use read-only probes for investigations. A build-only request ends at the artifact. Runtime checks need evidence from the specified environment.

## Choose the route

Read the matching references before the relevant steps.

- [Interop, build, and packaging](references/interop-build.md) for crossing the WSL–Windows boundary, diagnosing paths or networking, running scripts on the host or guest, copying source, and building or inspecting a Windows artifact.
- [Windows verification](references/windows-verification.md) for GUI and interactive sessions, updates, file locks, and leaving an app open for the user.
- [Storage](references/storage.md) before large builds, copies, extractions, or guest runs, when diagnosing space, or when temporary state remains on either side.
- [Windows Sandbox](references/windows-sandbox.md) for a clean install or first launch in a disposable Windows guest.

For example, if the request is “test this ZIP on a clean Windows machine”,
start with the supplied ZIP. Verify its hash in the guest, extract it there,
and try the requested operation. Rebuilding would change what you tested.

| Question | Where to check |
| --- | --- |
| Does shared logic work? | WSL. Xvfb and WSLg exercise Linux GUIs. |
| Does it compile for Windows? | A proven project cross-build or the Windows toolchain. |
| Can a new user install and start it? | Fresh Windows Sandbox or a suitable clean VM. |
| Does the tray icon work with the user's settings and monitors? | The intended Windows session and hardware. |

A Windows `.exe` launched via WSL interop runs on the **host**. To test inside
a guest, transfer it and invoke it there. Keep results from substitute
environments separate.

## Run and verify

State what counts as success. Track only what applies, usually in working notes.

- **Build.** Identify the source tree, branch and revision, including relevant
  uncommitted and untracked inputs. Check the editing distro and WSL generation,
  actual build OS, shell and tool versions, target architecture and runtime.
  Follow the project's commands. Trace the chosen inputs to the final package.
- **Files.** Choose a durable destination before creating temporary state.
  Track actual paths on both systems, backing volume, pre-existing contents,
  ownership and retention. Keep secrets and environment dumps out of records.
- **Trials.** Give each attempt a fresh ID, start time and result location.
  Correlate the command, working directory, PID, process start time, executable
  and exit status with the relevant session or guest. Carry the attempt ID
  through to returned results and compare package SHA-256 at handoffs.

Judge each requested stage on evidence from its receiver. Mark it **passed**
on the required observation, **failed** on a demonstrated mismatch, or
**unverified** if blocked or missing evidence. For example, an installer was
built, the guest failed to log in, and first launch remains unverified.

After failure or timeout, check for surviving guests and child writers before
retrying. Isolate the first failed step with a small input. Reuse an unchanged
package after checking its hash. Reject late results from prior attempts and
preserve the earlier failure alongside the retry outcome.

## Protect state and finish

- Stay within the authorization for installation, elevation, host changes, signing, publication, external transfers and disposal of existing data. Respect execution-policy denials, workspace restrictions, and safety controls. If one action is blocked, continue independent work that is permitted. VHDX maintenance and distro or host shutdown require separate authorization and impact checks.
- On new user input, first hold any closing, stopping, overwriting, or cleanup that could lose state needed for the request or a likely follow-up. Notify any workers, verify the hold and what still exists, and continue independent work. Resume held cleanup when the use is settled. A reply or elapsed time alone does not settle it. Explicit deletion instructions, retention deadlines, and safety constraints take priority.
- If asked to check a screen, say up front what you are keeping open. If access is uncertain, offer to check it. Promise to inspect the window only after confirming you can reach it in the intended session.
- Preserve volatile evidence before closing an owned app or guest. Confirm that writers and children have stopped. Protect changes made on either side since a copy and verify delivered files and evidence at their durable destination. Check temporary paths on both sides, including failed attempts. Clean only unnecessary, owned, inactive data whose identity you can verify at removal time. Preserve existing files, shared caches, user changes, and deliverables. Keep cleanup within the verified area without following links, junctions, reparse points, or other mounts. Recheck removal and report uncertainty.

Lead with the result and where the requested artifact is saved. Include the environment, verification evidence, and first blocked or failed stage as applicable. For retained resources, give the path or session, reason, approximate size or why it is unknown, and when and how cleanup can resume. Flag any deliverable still only in temporary storage.
