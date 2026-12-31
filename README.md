# Work Telemetry

A small, local-only Python CLI for measuring real command runs and recording manual task checkpoints, without collecting command arguments, output, labels, environment variables, or machine names. No network client, automatic retry, keepalive, telemetry server, or external runtime dependency.

**Status:** private release candidate, version 0.1.0. Licensed under [MIT](LICENSE). Not yet published. Linux/POSIX only; Python 3.10+ (tested platform listed in verification report).

## Quick start

From the repository root:

```sh
python3 -m worktelemetry observe --journal ./local-work.jsonl run -- python3 -c 'sum(i*i for i in range(10000))'
python3 -m worktelemetry observe --journal ./local-work.jsonl summary
TASK_ID=$(python3 -c 'import uuid; print(uuid.uuid4())')
python3 -m worktelemetry export --journal ./local-work.jsonl --task-id "$TASK_ID" --category coding --source local --stream development --out ./sanitized
python3 -m worktelemetry summary ./sanitized
```

Use the **same task UUID** for subsequent export of the same journal; a new observation run gets its own unique attempt ID. The exporter is idempotent for an unchanged journal/classification. Use fresh output directories for different tasks; do not truncate or edit a live journal. Heartbeats are recorded only while the requested child is running; exported at most once per 300 seconds per attempt. No background service.

For manual checkpoints, use `observe --journal FILE mark --id UUID --event checkpoint`. The ID must be the same attempt from an earlier started event. Manual marks accept only numeric elapsed/exit fields and a fixed reason category. Never infer a platform limit from missing final events, signal, or group OOM counter alone.

## What is measured

- Monotonic elapsed seconds, event UTC and exit status; incomplete attempt = unresolved_or_running, not proven killed.
- CPU user/system time of reaped children, not total machine CPU; peak RSS is the largest child peak, not sum of simultaneous children.
- Linux kernel uptime, logical CPUs visible to the process, and cgroup v2 memory/CPU/oom counters when membership is verified. These are group observations, not account quotas.
- A wrapper signal is forwarded to the child's process group; its exit status is measured separately.
- Sanitized export accepts fixed categories, UUIDs, bounded numeric values and known events only; deliberately ignores extra raw fields and never exports a free-text label or checkpoint.

## Privacy and limitations

Local journal and exports are private files. Timestamps, task IDs and resource counters still reveal activity patterns. Do not share real logs publicly. Tests and examples are synthetic. Export writes immutable individual JSON files locally; no remote publishing. Choose a trusted local directory; do not point at untrusted shared paths. An interrupted write may leave an incomplete journal line, which is ignored during export. No exact uptime/cost/CPU guarantees for a remote service. Signal forwarding and resource measurements are POSIX/Linux-specific, and cross-platform compatibility is not claimed.

## Verify

```sh
python3 -m unittest discover -s tests -v
```

No external package installation, production credentials, or network access required. See the verification report in the private candidate review.
