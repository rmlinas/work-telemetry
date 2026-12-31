# Release candidate verification

Local test date: 2026-12-31. Python 3.12.16 on Linux.

- `python3 -m unittest discover -s tests -v`: **13/13 passed**. Covers command success, failure and spawn error; child/wrapper SIGTERM; journal permissions and redaction; heartbeat suppression, idempotent and interrupted exports; invalid arguments/data; collision protection; duplicate IDs and conflicting streams; manual checkpoint/pause; unknown-field rejection.
- README quick-start workflow: passed with a synthetic command, one task and one finished attempt.
- `python3 -m compileall -q worktelemetry tests`: passed.
- Allowlisted text files only; searched for common key/token patterns and project-specific identifiers and checked Python imports for direct network modules. No matches in the verified source set. No actual usage records or production secrets included. These checks are not a guarantee of absence of every possible leak.
- Dependencies: Python standard library only. No package install, no third-party graphics, no downloaded files. The owner selected MIT on 2026-12-31; confirm third-party provenance during the independent review.
- Readability refactor of `telemetry.py` and `summary.py`: differential comparison against the previous implementation over 77 validation cases, 12 export scenarios and 2 summary scenarios found no behavior differences; 13/13 tests still pass.
- Packaging: `pyproject.toml` added (setuptools, Python >=3.10, MIT). `pip install .` build and install verified; the `observe`/`export`/`summary` workflow and the `worktelemetry` console script passed with synthetic data.
- Privacy re-audit of the full git history before publication: no credentials, tokens, personal email addresses, IP addresses, host names or usage records found; the git author uses the GitHub noreply address; test data is synthetic.
- Publication decision: the owner requested publication preparation on 2026-12-31 and approved the privacy audit results; changing repository visibility is the owner's action. Independent review is still recommended before public release. This report does not claim Windows/macOS support, Python 3.10 execution, or cloud/provider quotas.
