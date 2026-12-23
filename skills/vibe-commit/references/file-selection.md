# Choosing and Excluding Files

Run `SKILL.md` steps 1-2 first, also when the user asks only what to commit.

## Select one logical change

Group the implementation with its tests, the docs, CHANGELOG, README, or spec it
fulfills, the config or fixture it requires, and a dependency manifest with its
lockfile when the selected implementation needs the dependency. Split anything
whose only connection is that it was dirty at the same time; same-session or
same-plan provenance is not a reason to bundle.

## Exclude deliberately

Besides the paths `SKILL.md` step 4 names, leave out tool state, run workspaces
(stage durable specs, not output), and plans and specs unless already tracked as
owned changes or independently authorized. State any deliberately untracked
ambiguous path in the summary.

Never force-add an ignored path merely because it was named: show the rule and
line `git check-ignore -v <path>` prints and get explicit confirmation first.
For local config or secret-like data, this blocks including that path.

After unstaging a stray, re-inspect the index with
`git diff --cached --name-only`.
