# Verify the Windows app the user actually gets

## Find the receiver

Run this read-only query in the target Windows session before and after launch,
substituting the known executable name. [Win32_Process fields](https://learn.microsoft.com/en-us/windows/win32/cimwin32prov/win32-process)

```powershell
Get-CimInstance Win32_Process -Filter "Name = 'Example.exe'" |
    Select-Object ProcessId, ParentProcessId, CreationDate, SessionId, ExecutablePath
```

Pair PID with creation time. A launcher can exit successfully while a child
fails or a single-instance app forwards the document to an **existing** process.
Follow the request to the process that opened it. Check its session, executable
path and running version against the intended build. A file replaced on disk
may differ from the running image. Use the app's own build information where
available. State any gap if the path or version is inaccessible.

## Check the desktop

1. Match the window handle to the receiver and the intended interactive
   desktop. Check visibility, minimization and screen bounds, then observe the
   content. A remote logoff dialog also has a window. For a tray app, open it
   from the notification area.
2. Exercise a primary operation with approved test data. For example, open
   `C:\Test Data\日本語\sample.txt`, save a change and reopen the file.
   Limit capture to the intended window and test data. Avoid sending keys
   unless the foreground window and focused control are both confirmed.
3. For “leave it open”, recheck usability in the user's session after the
   launcher returns. Keep its files and profile available. For a requested
   exit, check for surviving children and background tasks. If you can only
   observe a process, say so. Distinguish what the user saw from what you
   observed yourself.

## Diagnose installation and replacement

- **Works only on the development machine.** Compare architecture, runtime,
  WebView2 if used, native DLLs, relative resource paths, permissions and
  existing settings. Change one dependency at a time where authorized.
  Record the original result separately from any repaired environment.
- **Upgrade.** Start a separate trial on a supported old version with known
  settings and harmless data. Follow the normal update path, reopen the data
  and compare settings and the actual receiver's version. A fresh installation
  skips migration. For stale UI, trace the shortcut, installed path and
  pre-existing instance.
- **Copy denied.** Check the exact path, access rights and open handles or
  loaded DLLs separately. If available, use [Process Explorer](https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer)
  to locate candidate holders. Confirm full path, owner, PID and start time.
  Close only an authorized idle test instance normally and confirm release
  before retrying. Preserve in-use instances and unsaved work. An authorized
  fresh destination can test the copy independently of replacement.
