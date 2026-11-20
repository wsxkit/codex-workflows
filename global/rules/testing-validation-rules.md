# Testing and Validation Rules

Use this module when code or project behavior changes, or when validation is requested.

## Validation strategy

- Use existing repository commands and choose the smallest reliable checks that cover the change.
- Start with targeted tests or checks; expand to type checks, lint, builds, integration tests, or broader suites when risk warrants it.
- Add or update tests when behavior changes and an established test pattern exists.
- Where practical, use the same focused checks before and after a bug fix or behavior-preserving refactor. For a bug fix, confirm the baseline reproduces the reported issue. For a refactor, compare the results to verify that behavior is preserved.
- Fix failures caused by the requested change and rerun the affected checks.
- Preserve existing assertions and the strength of existing checks when fixing failures. When the task requires a change to checks or coverage, explain the reason and impact.
- Do not fix unrelated failures without authorization; report them separately.
- Do not claim a check passed unless it was actually run and completed successfully.
- Do not run tests against production systems or non-disposable data without explicit authorization.

## Reporting

- Report the exact commands run and their pass, fail, or skipped status.
- Summarize relevant failures without hiding diagnostic context or exposing secrets.
- If a useful check cannot run, explain why and provide the exact command the user can run.
- Use concise manual verification steps when automated validation is unavailable.
