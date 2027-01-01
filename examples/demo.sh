#!/usr/bin/env bash
# Synthetic local showcase: two attempts for the same task, no external calls.
set -euo pipefail

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
python_bin=${PYTHON:-python3}
task_id=$("$python_bin" -c 'import uuid; print(uuid.uuid4())')
journal="$tmp/demo.jsonl"

"$python_bin" -m worktelemetry observe --journal "$journal" run -- \
  "$python_bin" -c 'sum(i*i for i in range(10000))'

if "$python_bin" -m worktelemetry observe --journal "$journal" run -- \
  "$python_bin" -c 'raise SystemExit(7)'; then
  echo "Expected the second synthetic command to fail." >&2
  exit 1
else
  code=$?
  [[ "$code" -eq 7 ]] || exit "$code"
fi

"$python_bin" -m worktelemetry export --journal "$journal" --task-id "$task_id" \
  --category coding --source local --stream development --out "$tmp/export"

"$python_bin" -m worktelemetry summary "$tmp/export" | "$python_bin" -c '
import json, sys
x = json.load(sys.stdin)
assert (x["tasks"], x["attempts"]) == (1, 2)
print("Tasks: {}".format(x["tasks"]))
print("Attempts: {}".format(x["attempts"]))
rows = sorted(x["results"], key=lambda r: r["exit_code"])
assert [(r["status"], r["exit_code"]) for r in rows] == [("finished", 0), ("failed", 7)]
for r in rows:
    print("{} exit={} elapsed={:.3f}s".format(r["status"], r["exit_code"], r["elapsed_s"]))
'
