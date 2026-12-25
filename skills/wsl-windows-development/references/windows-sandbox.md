# Verify a Windows app in Windows Sandbox

## Check fit and availability

Check edition, build, virtualization, feature status, resources, and organization policy. Windows Sandbox requires a supported edition (Home is unsupported) and AMD64 or supported Arm64. Budget disk, memory, and CPU for the workload beyond the feature minimums. Sandbox uses the host's OS build and supports one active instance at a time. Leave existing guests in use alone. [Overview](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/), [Prerequisites](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-install), [FAQ](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-faq)

The Store client on Windows 11 24H2 and later offers a CLI preview. Check `wsb.exe --version`, help, and `wsb list` on the actual host. The list covers only the current user. Use the `.wsb` file and an interactive connection where the older client is available. If Sandbox is unavailable, continue permitted artifact checks or use an authorized clean VM when it meets the goal. If the user specified Sandbox, report its result as unverified and label evidence from any alternative. Host installation, feature changes, upgrades, and restarts need authorization. [Client versions](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-versions), [CLI reference](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-cli)

A clean Sandbox run covers setup, missing dependencies, and the tested first-use workflow in that guest. Check a separate suitable environment for other OS builds, standard-user behavior, organization policy, real devices or GPU, and download provenance or SmartScreen behavior when those matter.

## Configure an offline attempt

For a known development artifact, create dedicated host directories for this attempt. Stage only the checked package and test inputs in the read-only share. Omit the writable share when observing through the guest desktop is enough. If results must come back as files, use a new empty writable share for that purpose. Guest writes there persist after disposal. Keep the workspace, home, profile, credentials, and signing material out of all shares. Give a suspicious package no writable share and rely on authorized external observation. Use guest-local space for installers or apps that need writable inputs.

Replace the example paths with existing absolute Windows paths and XML-escape their values. Confirm the effective settings, since host policy can restrict them. Explicitly disable facilities the test does not need. Allow only facilities needed for an authorized test and record the change. Networking normally defaults to enabled and `ReadOnly` to false. [Configuration options](https://learn.microsoft.com/en-us/windows/security/application-security/application-isolation/windows-sandbox/windows-sandbox-configure-using-wsb-file)

```xml
<Configuration>
  <Networking>Disable</Networking>
  <ClipboardRedirection>Disable</ClipboardRedirection>
  <AudioInput>Disable</AudioInput>
  <VideoInput>Disable</VideoInput>
  <PrinterRedirection>Disable</PrinterRedirection>
  <vGPU>Disable</vGPU>
  <MappedFolders>
    <MappedFolder>
      <HostFolder>C:\Example\trial-A\in</HostFolder>
      <SandboxFolder>C:\Input</SandboxFolder>
      <ReadOnly>true</ReadOnly>
    </MappedFolder>
    <MappedFolder>
      <HostFolder>C:\Example\trial-A\out</HostFolder>
      <SandboxFolder>C:\Results</SandboxFolder>
      <ReadOnly>false</ReadOnly>
    </MappedFolder>
  </MappedFolders>
</Configuration>
```

## Launch and observe

1. Record the new attempt ID, package SHA-256, fresh output location, and prelaunch guest state. For the CLI, pass the XML **string** to `wsb start --config` using the installed client's help and the host shell's quoting rules. Match the returned ID against `wsb list`. For the older client, open the `.wsb` from Windows and identify the new guest by launch time, launcher, and corresponding window. Leave it running if ownership is uncertain.
2. Use `wsb connect --id <id>` for GUI work. `wsb exec --id <id> --command <command> --run-as ExistingLogin` requires an active guest login. If login fails, restore that connection if possible and report interactive checks as unverified until it works. The older client supports manual interaction or a fixed, authorized `LogonCommand`. Prefer direct launch of an approved installer or manual interaction for first use. A fresh client may [block scripts by default](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_execution_policies). Respect host and guest policy before invoking scripts. [Interop and script policy](interop-build.md)
3. From the guest, verify the attempt, input mapping, and hash. Use a small start marker if returning files, or display the attempt and startup state in the guest if live retrieval is unsafe. Treat control-plane signals such as a visible window or a running guest ID as launch evidence. Confirm actual guest execution separately.
4. Unpack or install as a recipient would. Observe first launch and the requested operation. Save exit status and visible behavior for each phase, and record missing dependencies and any runtime added afterward. Prepare an update as its own attempt with the old version, known settings, and sample data. Verify what version ran and what persisted after the update. On supported Windows builds, rebooting inside the guest can preserve its state. A fresh run needs a newly created guest.

## Recover evidence and stop

`wsb exec` can return an exit code but cannot capture guest stdout or stderr. Use per-attempt logs where needed. For a file result, write a bounded, structured record under a temporary name and move it to the expected final name when the phase is complete. Validate the attempt ID, guest association, artifact hash, phase, process state, and expected observations against the host record. Name the process whose exit code was observed. An open GUI has no exit code yet. Corroborate relevant guest claims with direct observation of the GUI.

Treat guest output as untrusted. Use known names, regular file types, size limits, and expected formats. Never execute returned files. Read a live writable share only if the OS can anchor access through the parent directories, verify and read through the same handle without following links, and exclude replacement and concurrent writes. Rechecking path or size alone is insufficient. If safe live access is unavailable, observe in the guest and preserve volatile evidence outside it before stopping. Read host-side results after confirming all writers have exited, with the same containment and file-type checks. Hold recovery and removal if unexpected links, junctions, reparse points, or possible replacement prevent safe handling. [Windows links and junctions](https://learn.microsoft.com/en-us/windows/win32/fileio/hard-links-and-junctions)

If there is no start evidence, check guest identity, login, command startup, input mapping, and the result path individually. If it started without completing, check the last confirmed phase, installer prompts, and child processes. A timeout leaves the dependent stages unverified. Confirm whether the earlier attempt stopped before retrying. Give the next attempt a fresh ID and result directory, and reuse the verified package. Reject late, partial, or contradictory results for the current attempt.

When there is no hold and volatile evidence is safe, stop only the guest you own and can identify. For the CLI, use `wsb stop --id <id>` and confirm that ID is stopped or no longer listed in the same user's successful query. Closing a CLI guest's desktop can leave the instance running. For an older `.wsb` session, close the identified guest and verify that it ended. If you cannot establish shutdown, report what is still present or uncertain and keep dependent paths. After verified shutdown, recover and validate safely accessible results, save them with the deliverable, and use [storage cleanup](storage.md#verify-cleanup-and-space-recovered) for the host shares and configuration. [CLI and window lifecycle](https://learn.microsoft.com/en-us/windows/apps/dev-tools/winapp-cli/sandbox-execution#removing-an-app-and-ending-the-sandbox)
