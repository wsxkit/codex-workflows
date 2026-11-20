# Git and Commit Rules

Use this module before staging or committing changes.

## Authorization and safety

- Stage changes only when the user explicitly asks to stage or commit. A commit request authorizes staging only the changes needed for that commit, even when a file also contains unrelated changes.
- Commit, amend, rebase, reset, create tags, push (including force push), or open or update a PR only when the user explicitly authorizes the action.
- Never discard unrelated or pre-existing user changes.

## Before committing

- Inspect `git status`, staged and unstaged diffs, and relevant untracked files.
- Exclude unrelated changes, unexpected generated files, debug code, secrets, credentials, local configuration, and temporary files.
- Run the smallest relevant validation available for the committed change.

## Commit message

- Follow documented repository conventions and recent history.
- If no convention is clear, use Conventional Commits: `type(scope): concise imperative summary`.
- Use the language established by repository history; use English when history is mixed or unclear.
- Add a body only when rationale, risk, migration guidance, or behavior change is not obvious.
- After committing, report the commit hash and summarize the included files and validation.
