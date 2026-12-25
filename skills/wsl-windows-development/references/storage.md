# Storage across WSL and Windows

Use read-only measurements for an investigation. Before a large build, copy, extraction, or guest run, identify every filesystem the job writes to and estimate what will coexist at peak. For small routine work, check the relevant output paths and free space only.

## Measure the right filesystem

| Measure | Method |
| --- | --- |
| Size of task output | For a known Linux output directory, `du -x -s -B1 -- "$work"` measures allocated blocks on that filesystem. Inspect known Windows output directories separately without following links or reparse points. Label a sum of file lengths as logical bytes. Avoid double counting nested paths, hard links, or the same directory under two OS paths, and account for mount boundaries and read errors. |
| Linux free blocks and inodes | Run `df -B1 -- "$work"` and `df -i -- "$work"` in the writing distro. Use an existing parent before the directory is created. A path under `/mnt` may belong to a Windows volume. |
| WSL2 disk | Identify the distro and WSL generation with `wsl.exe --list --verbose`. When parsing redirected output, check the encoding first. It can be UTF-16LE without a BOM. Find the WSL2 distro's VHDX and record filesystem capacity, VHDX file length, and host allocation separately. Mark allocation unknown if you only have file length. [Locate the VHDX](https://learn.microsoft.com/en-us/windows/wsl/disk-space#how-to-locate-the-vhdx-file-and-disk-path-for-your-linux-distribution), [Measure sparse file allocation](https://learn.microsoft.com/en-us/windows/win32/fileio/obtaining-the-size-of-a-sparse-file) |
| Windows free space | For each destination and the VHDX, identify the backing Windows volume. In Windows PowerShell, use `Get-Volume -FilePath $existingFile` with an existing file on that volume. Record the volume identity and `SizeRemaining`. Count each volume once, including volumes mounted in directories. [Get-Volume reference](https://learn.microsoft.com/en-us/powershell/module/storage/get-volume?view=windowsserver2025-ps) |

A WSL2 filesystem can report more free space than Windows can allocate for its dynamic VHDX. Deleting Linux files frees space inside the filesystem. A conventional dynamic VHDX retains its host allocation after ordinary deletion, and the `sparseVhd` setting for new VHDs alone tells you little about an existing disk. [Dynamic VHD behavior](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/compact-vdisk), [WSL configuration](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)

For example, allow for 8 GiB of new VHDX allocation, a 5 GiB Windows copy, and a 4 GiB extraction on the same volume. The estimated peak is 17 GiB plus headroom. With 12 GiB free, reduce what will coexist or choose another authorized destination before starting. For separate volumes, check the peak and headroom of each one. A VHDX may reuse already allocated space, so the estimate is a budget and actual allocation requires measurement.

Include guest writes, output shares, intermediate archives, and concurrent jobs. Use a measured peak from a comparable run if possible. With low space or unknown destinations or capacity, stick to inspection or to a small trial with a known write limit. Leave enough headroom to stop your own running writer safely and for other work to continue. At that point stop starting new writes, stop an owned writer if safe, and preserve what is needed to resume.

## Control where writes go

Resolve paths from existing build and CI settings in the OS that writes them. Check the repo's `target`, `bin`, and `obj`, external outputs, extracted archives, and task folders under Windows `%TEMP%` and `%LOCALAPPDATA%`. Keep heavy Linux I/O on Linux storage and heavy Windows I/O on Windows storage. Copy only the required inputs. [Working across file systems](https://learn.microsoft.com/en-us/windows/wsl/filesystems)

Separate disposable work from user builds and shared caches. For Cargo, scope `--target-dir` or `CARGO_TARGET_DIR` to the invocation, check any separate build directory, and confirm all actual outputs. Pass paths in the format the executing Cargo understands. [Cargo build cache](https://doc.rust-lang.org/cargo/reference/build-cache.html)

Reuse a task-owned build directory only for the same inputs, toolchain, and configuration after its previous writers exit. Give each verification attempt a fresh output directory. Use a new empty area for a clean build. Follow any workspace temporary-area manager and verify the paths it actually controls and the effect of releasing a resource.

## Verify cleanup and space recovered

1. Honor holds on active apps, guests, profiles, and evidence. Preserve anything that would disappear on close. After stopping your own writers normally, capture final logs and compare both sides with the transfer baseline. Save needed files outside the work area and verify them there.
2. Reconcile actual contents with the creation record. Limit disposal to identified task-owned, inactive data. Preserve shared caches, preexisting build trees, other writers' data, modified copies, and deliverables. Where a path or parent can be replaced concurrently, use an OS operation that acts on the verified object without following links. If identity or containment cannot be guaranteed at removal time, hold that cleanup. Use the workspace's management mechanism for managed areas.
3. Recheck each removed path. Distinguish absence from access denial. Remeasure free space with the same units and paths when space was the goal. If a path disappeared but Linux space did not increase, check for open deleted files, hard links, the measured mount, and concurrent writes. If Windows space did not increase, check for remaining Windows output and measure VHDX allocation separately. Report before and after measurements when the cause or amount recovered is uncertain.

Treat VHDX compaction, relocation, sparse conversion, deletion, distro unregistering, and host restart as separate maintenance. `wsl --shutdown` stops all running distros. For authorized maintenance, verify the exact disk, supported procedure, other workloads, restorable backups, and a recovery route. Never shut down the distro running this task from inside it. Arrange any necessary offline work from Windows with a way to resume. [WSL commands](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)
