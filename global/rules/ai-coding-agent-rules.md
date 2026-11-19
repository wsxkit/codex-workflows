# Implementation Rules

Use this module for code implementation, bug fixes, and refactoring.

## Scope and approach

- Understand the relevant current behavior before editing.
- Define the target behavior and important edge cases for non-trivial changes.
- Prefer direct, readable code over premature abstraction or configuration.
- Introduce an abstraction only when it removes demonstrated duplication or clarifies a durable boundary.
- Match existing structure, naming, formatting, types, error handling, and localization.
- Keep business logic, I/O, and presentation separated when the project already follows that pattern.
- Preserve backward compatibility unless a breaking change is explicitly requested.
- Add comments only for non-obvious intent, constraints, tradeoffs, or external behavior.

## Readability and simplification

- Prioritize readability, clarity, and maintainability over short code or fewer lines; keep execution steps and their relationships explicit.
- Keep functions cohesive. Extract helpers when they clarify an independent responsibility or provide demonstrated reuse; avoid splitting a straightforward flow into many tiny functions for hypothetical reuse.
- Add decorators, classes, inheritance, static methods, property wrappers, context managers, or extra architectural layers only when they serve a concrete need. Preserve existing constructs that provide required behavior or resource safety.
- Prefer early returns and guard clauses to reduce unnecessary nesting in conditionals, exception handling, and resource-management blocks. Keep cleanup, error boundaries, and execution order intact.
- Use ordinary conditionals, loops, and explicit exception handling when they are easier to follow than dense comprehensions, nested ternaries, implicit tricks, or overly compact syntax. Keep simple idiomatic constructs when they remain clear.
- Use descriptive, consistent names that make each variable, function, and class understandable without repeatedly jumping to other definitions.
- Keep comments and docstrings concise and accurate. Explain purpose, design reasons, constraints, and key logic rather than restating the code; follow the global language default unless the project specifies another convention.
- During structural optimization, preserve features, business logic, public interfaces, and exception behavior unless the task explicitly requires changing them.
- When simplifying asynchronous execution, context propagation, exception handling, resource cleanup, concurrency, or data safety, preserve their correctness guarantees. Do not remove protective mechanisms merely to make the code shorter.
- Keep the optimization within the requested scope. Avoid new third-party dependencies or extra layers introduced solely to demonstrate a design pattern.

## Delivering optimized code

- When returning optimized code in chat, provide a complete usable result for the requested scope rather than disconnected fragments, followed by a brief explanation of the main changes and reasons.
- When editing workspace files directly, complete the changes in those files and summarize them with file references; reproduce full code in the response when explicitly requested.
- Call out any intended behavior changes, compatibility risks, and unverified assumptions separately.

## Task scaling

- Trivial change: make the minimal edit; no formal plan is required.
- Normal change: establish concise success criteria and inspect the affected surfaces.
- High-risk change: state material risks, compatibility impact, rollback approach, and validation needs before broad edits.

High-risk changes include public API or ABI changes, database migrations, architecture refactors, authentication or authorization changes, and CI/CD or release changes.

## Completion

- Add or update tests when behavior changes and the repository has an established test pattern.
- Update documentation when setup, public behavior, commands, configuration, or developer workflow changes.
- Remove temporary debug code and verify that every changed line supports the request, required validation, or required documentation.
- Mention unrelated issues separately instead of fixing them silently.
