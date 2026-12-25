# Build across WSL and Windows

## Locate the boundary

| Symptom | Smallest useful check |
| --- | --- |
| Missing `.exe` or failure before application output | Try `command -v powershell.exe` and check the expected executable's location. In [WSL interop settings](https://learn.microsoft.com/en-us/windows/wsl/wsl-config#interop-settings), `enabled` controls launches and `appendWindowsPath` controls lookup. For `UtilBindVsockAnyPort` or access denial, identify which layer refused the launch. Leave restrictions intact. |
| UNC error or misplaced relative output | Check the receiving tool's working directory and open a known input there. `wslpath -w` translates a name. The tool still needs to support that path and working directory. If UNC is unsupported, stage selected files in a dedicated Windows-local directory and set the working directory explicitly. |
| Slow build under `/mnt/c` | Identify which OS runs the I/O-heavy step. Prefer Linux storage for Linux tools and Windows storage for Windows tools. Measure the same workload before moving a tree. Moving just the intermediate output may suffice. |
| Hot reload misses saves | Verify the watcher sees the changed bytes. Compare change notifications with a small control on the watcher's native file system. [Missed notifications](https://github.com/microsoft/WSL/issues/4739) have been reported for Windows edits on a Windows mount watched from WSL2. |
| Frontend cannot reach a local API | Identify client, listener, address, port and [network mode](https://learn.microsoft.com/en-us/windows/wsl/networking). Under WSL2 NAT, Windows can usually reach WSL via localhost. For the reverse direction check the Windows host IP and listener binding. Mirrored mode supports IPv4 loopback both ways. Probe the authorized endpoint from the real client before considering any bind or firewall change. |

## Check what Windows received

In WSL Bash, set `source_file` to the absolute path of a known, non-secret
regular file. This read-only example passes one Windows path as data using
[WSLENV](https://learn.microsoft.com/en-us/windows/wsl/filesystems#share-environment-variables-between-windows-and-wsl).
It overrides the forwarding list for this invocation only. Use an unused
variable name.

```bash
win_file=$(wslpath -w "$source_file") &&
  sha256sum -- "$source_file" &&
  WSL_CHECK_FILE="$win_file" WSLENV=WSL_CHECK_FILE/w \
  powershell.exe -NoProfile -NonInteractive -Command '
    $ErrorActionPreference = "Stop"
    $hash = (Get-FileHash -LiteralPath $env:WSL_CHECK_FILE -Algorithm SHA256).Hash
    if (-not $hash) { exit 1 }
    $hash
  '
```

Require two nonempty SHA-256 digests that match ignoring case. The command
prints them for comparison. A match proves PowerShell could read those bytes.
Check the build tool separately, especially for UNC paths.

- Keep data out of command strings. For a reviewed PowerShell script, use
  `-File` with separate arguments. [Start-Process](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/start-process#-argumentlist)
  joins its argument list into one string. Verify the received arguments,
  especially with spaces or non-ASCII names. Check line endings, script
  encoding and log decoding independently. [Windows PowerShell 5.1](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_character_encoding)
  can misread BOM-less UTF-8 scripts.
- Check `Get-ExecutionPolicy` and `Get-ExecutionPolicy -List` on the executing
  side before using scripts, including in a guest. A policy refusal fails
  that launch. Leave policy in force and mark unreached tests unverified.
- Handle launch errors first. Save [`$LASTEXITCODE`](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables#lastexitcode)
  immediately after each synchronous native command. Interpret it for that
  tool and record the full code and meaning on Windows. Return a small
  status to Bash with `exit` (e.g. 0 for success, 1 for failure). A Windows
  exit of 256 can arrive as 0 in Bash. Preserve special outcomes such as
  [MSI 3010](https://learn.microsoft.com/en-us/windows/win32/msi/error-codes)
  (success with restart required) and leave restart-dependent checks pending.
  For asynchronous tools, identify and wait for the relevant process and take
  its own exit status. Save Bash `PIPESTATUS` immediately after a pipeline.
  [Robocopy](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/robocopy#exit-return-codes)
  codes of 8 or more include failure. Lower codes may include extras or
  mismatches. Verify required files independently.

## Stage only when needed

1. Derive inputs from project instructions, build definitions and lockfiles.
   Include selected working changes, required untracked and hidden files,
   generated inputs and actual submodule contents at the intended revision.
   Check links and case-only name collisions before copying. Exclude secrets,
   unrelated history, caches and stale outputs.
2. Record relative paths and SHA-256 digests at transfer and verify them at
   the destination. If the copy alone fails with a missing type such as
   `CS0246`, check the manifest, references and generation steps before
   changing source.
3. Before resync, overwrite or cleanup, compare **both sides** with the
   transfer baseline, including additions and deletions. Refresh and recheck
   source-only changes. Preserve copy-only edits such as regenerated
   lockfiles. Reconcile only authorized changes. Keep both versions of a
   conflict and leave the affected paths intact until resolved.

## Build for the intended runtime

Follow the project's build and test commands. Confirm the actual OS, SDK,
compiler, linker, architecture, profile, features and output directory. A
passing project build covers only that project. Check which tests actually ran,
including skips. These Windows examples assume matching project settings.

- **Rust/MSVC** — `cargo.exe build --locked --release --target x86_64-pc-windows-msvc`.
  Confirm the Windows toolchain and target libraries. [Rust](https://doc.rust-lang.org/rustc/platform-support/windows-msvc.html)
  does not officially support MSVC cross-compilation from non-Windows hosts.
  Check the [Cargo output](https://doc.rust-lang.org/cargo/reference/build-cache.html)
  for the triple and profile, including separate intermediate directories.
- **.NET** — `dotnet.exe publish App.csproj -c Release -r win-x64 --self-contained false`
  expects a compatible installed runtime. Check the [publish directory](https://learn.microsoft.com/en-us/dotnet/core/tools/dotnet-publish).
  For apps targeting [.NET 8 and later](https://learn.microsoft.com/en-us/dotnet/core/compatibility/sdk/8.0/runtimespecific-app-default),
  the RID alone does not imply a bundled runtime. For [MSB3644](https://learn.microsoft.com/en-us/visualstudio/msbuild/errors/msb3644),
  match the requested framework and version against available reference assemblies.

## Inspect the package

Record path, size, version, architecture and SHA-256 of the exact ZIP, MSI or
installer, after signing if applicable. Check layout, native DLLs, resources,
documentation contents and unexpected entries. Extract only safe archives to
a fresh dedicated location. Reject paths escaping the destination, links,
collisions and unbounded expansion before extraction. Compare the extracted
files with the intended payload. Two archives can carry identical files yet
have different hashes. Reuse payload checks only where the files match and
repeat package-specific checks on the bytes to be delivered.
