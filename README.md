# Work Telemetry

**Know what actually happened to a coding task, without uploading its code, prompts, or logs.**

Work Telemetry is a local-first Python CLI for developers, automation authors, and people running coding agents or long-running test suites. It records when a real command starts, finishes, fails or is interrupted, and what measurable CPU and memory resources it used. It also lets you track manual checkpoints and separate multiple attempts at the same task.

No server, account, API key, runtime dependencies or automatic uploads. MIT licensed.

## Screenshot

![Work Telemetry demo summary for two local attempts](docs/screenshots/work-telemetry.png)

Captured from `bash examples/demo.sh`.

## Why use it?

| Problem | What Work Telemetry provides |
|---|---|
| A build or agent session disappears before it finishes | An explicit unresolved status when there is no final event, rather than a guessed failure reason. |
| A command is retried in a new session | A stable task ID and separate attempt IDs, so retries stay distinguishable. |
| You want to compare two test runs or coding workflows | Elapsed time, observed exit codes, CPU time and available resource measurements, without reading command output. |
| You need to inspect or archive activity safely | Allowlisted local JSON events with timestamps and numeric measurements; no command arguments, output, free-text labels, credentials or paths. |

It works alongside your existing tools. It does **not** orchestrate AI agents, estimate token usage, monitor individual API calls, restart failed commands, or extend service quotas.

## Showcase: one task, two attempts

```text
   your explicitly launched command
                 │
                 ▼
        observe → JSONL journal (private)
                 │
                 ▼
        export → allowlisted event JSON (private)
                 │
                 ▼
        summary → task / attempt report
```

Try the included [demo](examples/demo.sh) from the repository root:

```sh
bash examples/demo.sh
```

It runs two short synthetic commands under the same task ID: one completes successfully, one exits with code 7. The CLI exports their observations and presents a compact summary:

```text
Tasks: 1
Attempts: 2
finished exit=0
failed exit=7
```

The actual demo also measures elapsed time and reports the number of exported events. It uses a temporary directory, cleans it on exit, and does not contact any network service.

## Quick start

Requirements: Python 3.10+ and Linux/POSIX. Linux with Python 3.12 has been tested; the CI matrix is configured for Python 3.10–3.12. See [verification](VERIFICATION.md) for what has actually run.

From a checkout, the CLI works directly with your Python interpreter, without installing anything:

```sh
python3 -m worktelemetry observe --journal ./local-work.jsonl run -- python3 -c 'sum(i*i for i in range(10000))'
python3 -m worktelemetry observe --journal ./local-work.jsonl summary
TASK_ID=$(python3 -c 'import uuid; print(uuid.uuid4())')
python3 -m worktelemetry export --journal ./local-work.jsonl --task-id "$TASK_ID" --category coding --source local --stream development --out ./sanitized
python3 -m worktelemetry summary ./sanitized
```

Optionally install the package in a virtual environment to use the shorter console command. Installation requires a compatible setuptools build environment; there are no runtime dependencies.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install .
worktelemetry --help
```

This project is distributed as source; no PyPI publication is claimed.

### The three commands

| Command | Purpose |
|---|---|
| `observe --journal FILE run -- COMMAND ...` | Run an explicit child command once and write start, heartbeat, termination and available numeric resource data. |
| `observe --journal FILE mark --id UUID --event EVENT` | Record a manual task checkpoint or state transition for a known attempt. |
| `observe --journal FILE summary` | Inspect an existing local journal. |
| `export --journal FILE --task-id UUID --category ... --source ... --stream ... --out DIR` | Export allowlisted JSON events locally; strip unknown fields. |
| `summary DIR` | Read sanitized events and show tasks, attempts, states and latest measured values with observation times. |

For a complete list of options, use `python3 -m worktelemetry observe --help` or `python3 -m worktelemetry export --help`.

Use the **same task UUID** for subsequent export of the same journal; a new observation run gets its own unique attempt ID. The exporter is idempotent for an unchanged journal/classification. Use fresh output directories for different tasks; do not truncate or edit a live journal. Heartbeats are recorded only while the requested child is running; exported at most once per 300 seconds per attempt. No background service.

For manual checkpoints, use `observe --journal FILE mark --id UUID --event checkpoint`. The ID must be the same attempt from an earlier started event. Manual marks accept only numeric elapsed/exit fields and a fixed reason category.

## What is measured

- Monotonic elapsed seconds, event UTC and exit status; incomplete attempt = `unresolved_or_running`, not proven killed.
- CPU user/system time of reaped children, not total machine CPU; peak RSS is the largest child peak, not sum of simultaneous children.
- Linux kernel uptime, logical CPUs visible to the process, and cgroup v2 memory/CPU/OOM counters when membership is verified. These are group observations, not account quotas.
- A wrapper signal is forwarded to the child's process group; its exit status is measured separately.
- Sanitized export accepts fixed categories, UUIDs, bounded numeric values and known events only; deliberately ignores extra raw fields and never exports a free-text label or checkpoint.

## Privacy and limitations

Local journal and exports are private files. Timestamps, task IDs and resource counters still reveal activity patterns. Do not share real logs publicly. Tests and examples are synthetic. Export writes immutable individual JSON files locally; no remote publishing. Choose a trusted local directory; do not point at untrusted shared paths. An interrupted write may leave an incomplete journal line, which is ignored during export. No exact uptime/cost/CPU guarantees for a remote service. Signal forwarding and resource measurements are POSIX/Linux-specific, and cross-platform compatibility is not claimed. Never infer a platform limit from missing final events, signal, or group OOM counter alone.

## Verify and contribute

```sh
python3 -m unittest discover -s tests -v
bash examples/demo.sh
```

No external runtime dependency, production credentials or network access required to run these checks. Report bugs with synthetic reproduction steps instead of real journals. Contributions that improve portability, observation accuracy, input validation or privacy are welcome; add a focused regression test.

[MIT license](LICENSE) · [Verification report](VERIFICATION.md)
