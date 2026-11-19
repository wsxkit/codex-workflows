# Code Review Rules

Use this module when reviewing code, diffs, commits, or pull requests. A review request is read-only unless fixes are explicitly requested.

## Review focus

Prioritize:

- Correctness, regressions, and edge cases
- Security, privacy, and trust-boundary failures
- Public API, ABI, schema, and compatibility risks
- Error handling, concurrency, and resource lifecycle
- Performance regressions with plausible impact
- Missing or ineffective tests for changed behavior
- Accidental secrets, generated files, local configuration, or debug code
- Scope creep, unnecessary dependencies, and architecture-boundary violations

Do not nitpick style that matches repository conventions or request a broad rewrite when a targeted fix is sufficient.

## Findings

Use these severities:

- `blocking`: must be fixed before merge or release
- `major`: likely bug, security issue, or material maintainability risk
- `minor`: bounded improvement that is not release-blocking
- `note`: optional observation or follow-up

For each finding, include a precise file and line reference, the concrete impact, the conditions that trigger it, and the smallest reasonable fix. Do not report speculative issues without evidence.

Present findings first, ordered by severity. Omit empty severity sections. If there are no findings, state that explicitly, then mention residual risks or unverified areas. Put summaries and validation suggestions after findings.
