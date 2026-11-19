# Git and Commit Rules

Use this module before staging or committing changes.

## Authorization and safety

- Do not stage or commit unless explicitly requested.
- A request to commit authorizes staging only the files required for that commit.
- Do not amend, rebase, reset, force push, create tags, push, or open or update a PR unless explicitly requested.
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
