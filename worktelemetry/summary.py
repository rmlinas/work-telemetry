#!/usr/bin/env python3
"""Read only sanitized telemetry; unresolved means no terminal event, not proven killed."""
import argparse
import json
import pathlib

from .telemetry import MEASUREMENTS, validate

TERMINAL_STATUSES = {"finished", "failed", "interrupted", "paused"}
RESULT_MEASUREMENT_KEYS = (
    "elapsed_s",
    "exit_code",
    "signal",
    "termination_kind",
    *MEASUREMENTS,
)


def summary(root):
    attempts = {}
    tasks = set()
    streams = {}
    event_ids = set()
    task_streams = {}
    attempt_keys = {}
    for path in sorted(pathlib.Path(root).glob("events/**/*.json")):
        e = validate(json.loads(path.read_text()))
        stream = e.get("stream", "legacy")
        if e["event_id"] in event_ids:
            raise ValueError("duplicate event ID")
        event_ids.add(e["event_id"])
        if e["task_id"] in task_streams and task_streams[e["task_id"]] != stream:
            raise ValueError("task assigned to conflicting streams")
        task_streams[e["task_id"]] = stream
        key = (stream, e["task_id"])
        if (
            e["attempt_id"] in attempt_keys
            and attempt_keys[e["attempt_id"]] != key
        ):
            raise ValueError("attempt assigned to conflicting task/stream")
        attempt_keys[e["attempt_id"]] = key
        attempts.setdefault((stream, e["attempt_id"]), []).append(e)
        tasks.add(e["task_id"])
    results = []
    for (stream, attempt), items in attempts.items():
        items.sort(key=lambda x: x["utc"])
        latest = items[-1]
        status = (
            latest["event"]
            if latest["event"] in TERMINAL_STATUSES
            else "unresolved_or_running"
        )
        streams.setdefault(stream, {"tasks": set(), "attempts": 0})
        streams[stream]["tasks"].add(latest["task_id"])
        streams[stream]["attempts"] += 1
        result = {
            "stream": stream,
            "task_id": latest["task_id"],
            "attempt_id": attempt,
            "category": latest["category"],
            "source": latest["source"],
            "first": items[0]["utc"],
            "last": latest["utc"],
            "status": status,
        }
        # Only latest actual measurements, preserving observation time; no wall-time extrapolation.
        for key in RESULT_MEASUREMENT_KEYS:
            observations = [e for e in items if key in e]
            if observations:
                result[key] = observations[-1][key]
                result.setdefault("measured_at", {})[key] = observations[-1]["utc"]
        if status == "unresolved_or_running":
            result.pop("termination_kind", None)
            result.get("measured_at", {}).pop("termination_kind", None)
        results.append(result)
    return {
        "tasks": len(tasks),
        "attempts": len(results),
        "streams": {
            k: {"tasks": len(v["tasks"]), "attempts": v["attempts"]}
            for k, v in sorted(streams.items())
        },
        "results": results,
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root")
    a = p.parse_args()
    print(json.dumps(summary(a.root), indent=2))


if __name__ == "__main__":
    main()
