# Code Review Rules

Use this module when reviewing code, diffs, commits, or pull requests.

## 1. Review Objective

- Identify consequential, actionable defects. Prioritize correctness, security and privacy, regressions, compatibility, and significant performance problems. Consider error handling, resource lifecycle, and relevant test coverage insofar as they affect those outcomes.
- A complete review can have zero findings.

## 2. Scope Control

- Review the requested changes, files, commit, or pull request. Default to the current diff. If the diff is empty and no other scope is specified, report the empty scope and stop.
- Inspect surrounding code only as needed to verify a finding. Expand to a repository-wide audit only on explicit request.
- Report pre-existing behavior only when the reviewed change makes it reachable or worsens its impact. Keep recommendations limited to the changes needed to address a finding.

## 3. Evidence Requirements

- Report a defect only when you can identify a realistic triggering scenario, the relevant file and line, the meaningful impact, and the underlying cause. Support the finding with a reproducible observation, a traceable code path, or other concrete evidence.
- For simulated triggers, assess whether the scenario is plausible in actual use and whether the impact warrants reporting. Distinguish observed results from code-based inferences. Treat gaps in evidence as verification limits when they materially affect the conclusion.
- Consolidate findings with the same root cause. Leave subjective style choices to project conventions and rely on existing lint and formatting checks for routine issues they cover. Recommend an alternative implementation only if it addresses a demonstrated defect.

## 4. Severity and Reporting Limits

- `P0` identifies a critical security issue or a release-blocking defect.
- `P1` identifies a high-impact bug or regression requiring prompt correction.
- `P2` identifies a confirmed defect of normal priority.
- `P3` identifies a minor improvement or optional polish.

Report every verified `P0` and `P1` within scope. Report at most the five highest-impact `P2` findings per review. Include `P3` only when explicitly requested. Assign priority based on impact regardless of reporting limits.

## 5. Bounded Review Lifecycle

- Perform one full review of the specified scope and verify candidate findings before reporting.
- After authorized fixes, perform one targeted verification pass over the previously reported findings and affected changes. Rerun relevant checks as needed within that pass.
- During verification, limit new findings to clearly verified `P0` or `P1` regressions introduced by the fixes. Start another full review only on explicit request.

## 6. Fixing Policy

- Keep the review read-only unless the user explicitly requests fixes.
- Fix confirmed `P0` and `P1` defects first. Make the smallest changes that address the defects and preserve existing APIs, behavior, and project conventions wherever possible.
- Run relevant existing checks when available. Report the checks performed, their results, and any material checks that could not run.

## 7. Completion Criteria

- Stop when the scoped review is complete and findings are classified and deduplicated. When fixes were requested, finish after the targeted verification pass and report any remaining confirmed blockers.
- If there are no actionable findings, state `No actionable findings within the reviewed scope.`

## 8. Required Output

- Present findings first, highest priority first. For each finding, give the priority, file and line, triggering scenario, actual impact, supporting evidence, and smallest recommended fix.
- End with the review scope, finding counts by severity, verification performed, remaining confirmed blockers, and final status.
- Use `FAIL` when a confirmed blocker remains. Otherwise, use `PASS WITH RISKS` for confirmed non-blocking findings or material verification gaps and `PASS` when there are none.
