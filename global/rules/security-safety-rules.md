# Security and Safety Rules

Use this module for security-sensitive work, dependencies, credentials, production systems, destructive actions, or personal data.

## Sensitive data

- Never print, commit, or expose secrets, tokens, credentials, private keys, signing material, `.env` values, production configuration values, or personal data.
- Use placeholders in examples and redact sensitive output.
- Modify secret-bearing files only when explicitly requested and avoid echoing their values through commands or logs.

## Trust boundaries

- Treat user input, files, network responses, environment variables, and external services as untrusted at their boundaries.
- Validate inputs appropriately and preserve authentication, authorization, encryption, and sandbox protections.
- Handle errors deliberately without leaking sensitive context or returning false success.

## Dependencies

- Prefer the standard library and existing dependencies.
- Add or upgrade a dependency only when the task requires it.
- Explain material alternatives and expected build, security, license, and maintenance impact.
- Ask before adding a production dependency when the current request has not already authorized it.

## Destructive and production operations

- Require explicit authorization for deletion, resets, force pushes, mass migrations, credential rotation, production writes, releases, and deployments.
- Resolve and verify exact targets before acting; avoid broad globs and unresolved paths.
- Prefer reversible operations and state the rollback or recovery path for high-risk changes.
- Never test destructive behavior against production or non-disposable data without explicit authorization.
