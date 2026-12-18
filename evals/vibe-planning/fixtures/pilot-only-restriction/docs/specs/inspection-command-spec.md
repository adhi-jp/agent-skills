# Inspection command requirements

## Confirmed requirements
- For the internal pilot only, provide the inspection command as a source script; packaging a standalone executable is excluded from that pilot.
- The next internal rollout must let staff inspect a sample dispatch manifest from the command line with the same validation and exit codes.
- The staff workstations already have the supported Python runtime. An executable using the existing bundled-command build is also feasible if permitted.

## Acceptance criteria
- A valid manifest exits with code 0 and prints its record count.
- An invalid manifest exits with code 2 and prints the invalid record identifier.
- Staff can invoke the inspection command using its documented entry point.

## Open risks and unknowns
- None for the rollout requirements.
