# Repository instructions

Read [the master skill](skills/SKILL.md) before changing the application. Follow [the security checklist](docs/security/SECURITY_CHECKLIST.md) and consult [the security review skill](skills/security-review.md) when available.

- Build with React in JavaScript and JSX, Django REST Framework, and PostgreSQL. Keep the architecture simple and maintainable. TypeScript and Docker are prohibited.
- Call Gemini only from Django and keep S3 objects private. Design and verify security controls alongside each affected feature.
- Stay within the requested scope, preserve user work, and obtain approval for new dependencies. Keep secrets out of source, output, and history. Avoid destructive commands.
- Verify the implementation and report actual results, failures, checks you could not run, and files created, modified, or deleted.
- Use read-only Git commands to verify work. Preserve existing staged and unstaged changes. Wait for explicit approval before staging, committing, or pushing. Group related work into meaningful milestones. Do not automatically create or switch branches, modify Git configuration, rewrite history, or force-push.
