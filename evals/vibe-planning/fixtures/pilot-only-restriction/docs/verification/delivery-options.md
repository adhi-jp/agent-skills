# Local delivery evidence

A local technical spike on the same sample manifests exercised two existing delivery mechanisms.

- Source script: `python3 src/inspection/inspect_manifest.py <sample>`.
  The supported staff runtime is already installed. Staff must select that runtime when invoking the script.
- Standalone executable: `make inspection-bundle`, then `dist/inspection <sample>`.
  The existing bundle target builds without additional accounts, software installations, paid services, or external data.
  A self-contained executable avoids selecting a runtime.

Both mechanisms passed the spike's valid-manifest and invalid-manifest checks.
They use the same inspector. The spike establishes technical feasibility only; it is not an acceptance run for the next rollout.
