# Release candidate verification

Local test date: 2026-12-31. Python 3.12.16 on Linux.

- `python3 -m unittest discover -s tests -v`: **13/13 passed**. Covers command success, failure and spawn error; child/wrapper SIGTERM; journal permissions and redaction; heartbeat suppression, idempotent and interrupted exports; invalid arguments/data; collision protection; duplicate IDs and conflicting streams; manual checkpoint/pause; unknown-field rejection.
- README quick-start workflow: passed with a synthetic command, one task and one finished attempt.
- `python3 -m compileall -q worktelemetry tests`: passed.
- Allowlisted text files only; searched for common key/token patterns and project-specific identifiers and checked Python imports for direct network modules. No matches in the verified source set. No actual usage records or production secrets included. These checks are not a guarantee of absence of every possible leak.
- Dependencies: Python standard library only. No package install, no third-party graphics, no downloaded files. The owner selected MIT on 2026-12-31. The subsequent independent review found no private project identifiers or matching secret patterns in 18 distinct historical text blobs across 8 commits; non-personal commit author addresses were confirmed. This is a bounded check, not a proof of absence of all private content.
- Readability refactor of `telemetry.py` and `summary.py`: differential comparison against the previous implementation over 77 validation cases, 12 export scenarios and 2 summary scenarios found no behavior differences; 13/13 tests still pass.
- Packaging: `pyproject.toml` added (setuptools, Python >=3.10, MIT). `pip install .` build and install verified; the `observe`/`export`/`summary` workflow and the `worktelemetry` console script passed with synthetic data.
- Privacy re-audit of the full git history before publication: no credentials, tokens, personal email addresses, IP addresses, host names or usage records found; the git author uses the GitHub noreply address; test data is synthetic.
- Publication decision: the owner requested publication preparation on 2026-12-31; changing repository visibility remains a separate decision. Independent rerun of 13/13 unit tests and offline package install / console CLI passed on Linux Python 3.12.16; both original Actions runs were not started due to account billing/spending limits. CI cannot be marked passed. This report does not claim Windows/macOS support, Python 3.10 execution, or cloud/provider quotas.

- Showcase: `bash examples/demo.sh` passed (1 synthetic task, 2 attempts, exit statuses 0 and 7, 4 exported events); 13/13 unit tests and compileall passed again on Linux Python 3.12.16.
- CI workflow now pins the official `actions/checkout` v4 and `actions/setup-python` v5 refs to verified full commit SHAs; checkout credentials are not persisted and the workflow token is contents-read only. The new CI has not yet been run successfully.
