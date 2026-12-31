# Release candidate verification

Local test date: 2026-12-31. Python 3.12.16 on Linux.

- `python3 -m unittest discover -s tests -v`: **13/13 passed**. Covers command success, failure and spawn error; child/wrapper SIGTERM; journal permissions and redaction; heartbeat suppression, idempotent and interrupted exports; invalid arguments/data; collision protection; duplicate IDs and conflicting streams; manual checkpoint/pause; unknown-field rejection.
- README quick-start workflow: passed with a synthetic command, one task and one finished attempt.
- `python3 -m compileall -q worktelemetry tests`: passed.
- Allowlisted text files only; searched for common key/token patterns and project-specific identifiers and checked Python imports for direct network modules. No matches in the verified source set. No actual usage records or production secrets included. These checks are not a guarantee of absence of every possible leak.
- Dependencies: Python standard library only. No package install, no third-party graphics, no downloaded files. The owner selected MIT on 2026-12-31; confirm third-party provenance during the independent review.
- No independent reviewer yet. Publication decision: **BLOCKED** pending independent review and explicit publication approval. This report does not claim Windows/macOS support, Python 3.10 execution, or cloud/provider quotas.
