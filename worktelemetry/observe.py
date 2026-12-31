#!/usr/bin/env python3
"""Measure genuine work; observe one explicitly requested workload without retries or keepalive."""
import argparse, datetime as dt, json, os, pathlib, signal, subprocess, sys, time, uuid
from .resources import environment, children_usage, terminal_usage

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def write_event(path, run, event, **fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"schema": 2, "id": run, "event": event, "utc": now(), **fields}
    # Each line is a separate append; no command arguments, output, or credentials.
    raw = (json.dumps(data, ensure_ascii=False) + "\n").encode()
    fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | getattr(os, "O_NOFOLLOW", 0), 0o600)
    os.fchmod(fd, 0o600)
    try:
        written = os.write(fd, raw)
        if written != len(raw): raise OSError("short journal write")
        os.fsync(fd)
    finally:
        os.close(fd)

def events(path):
    if not path.exists():
        return []
    out=[]
    with path.open(encoding="utf-8") as file:
        for i,line in enumerate(file,1):
            try: out.append(json.loads(line))
            except ValueError: print(f"Incomplete journal line {i}; ignored", file=sys.stderr)
    return out

def summary(path):
    groups={}
    for e in events(path):
        groups.setdefault(e["id"],[]).append(e)
    for run, rows in groups.items():
        first,last=rows[0],rows[-1]
        status=last["event"] if last["event"] in ("finished","failed","interrupted","paused") else "unresolved_or_running"
        print(json.dumps({"id":run,"first":first["utc"],
            "last":last["utc"],"status":status,"elapsed_s":last.get("elapsed_s"),
            "exit_code":last.get("exit_code"),"termination_kind":last.get("termination_kind")},ensure_ascii=False))

def run_command(args,path):
    run=uuid.uuid4().hex; start=time.monotonic(); child=None
    baseline=children_usage(); initial=environment()
    def elapsed(): return round(time.monotonic()-start,3)
    write_event(path,run,"started",kind="command",
                interval_s=args.interval,logical_cpus=os.cpu_count(),**initial)
    print(f"Work journal ID: {run}",file=sys.stderr,flush=True)
    command=args.command[1:] if args.command and args.command[0]=="--" else args.command
    if not command:
        write_event(path,run,"failed",elapsed_s=elapsed(),exit_code=2,termination_kind="spawn_error")
        return 2
    received=[]
    def forward(signum,frame):
        received.append(signum)
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid,signum)
            except ProcessLookupError: pass
    old={sig:signal.signal(sig,forward) for sig in (signal.SIGINT,signal.SIGTERM)}
    try:
        child=subprocess.Popen(command,start_new_session=True)
        while True:
            try:
                code=child.wait(timeout=args.interval); break
            except subprocess.TimeoutExpired:
                write_event(path,run,"heartbeat",elapsed_s=elapsed(),**environment())
        kind="interrupted" if code<0 or received else "finished" if code==0 else "failed"
        observed=environment()
        # A change in the shared group counter is supporting evidence, not proof this child was OOM-killed.
        if "cgroup_oom_kill_count" in initial and "cgroup_oom_kill_count" in observed:
            delta=observed["cgroup_oom_kill_count"]-initial["cgroup_oom_kill_count"]
            if delta>=0: observed["cgroup_oom_kill_delta"]=delta
        write_event(path,run,kind,elapsed_s=elapsed(),exit_code=code,
                    signal=received[-1] if received else -code if code<0 else None,
                    termination_kind="wrapper_signal" if received else "signal" if code<0 else "exit",
                    **observed,**terminal_usage(baseline))
        return 128+received[-1] if received else 128-code if code<0 else code
    except OSError:
        if child is not None:
            # Journal failure is not a spawn failure. Reap the explicitly started child.
            if child.poll() is None:
                try: os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError: pass
                try: child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try: os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                    child.wait()
            raise
        write_event(path,run,"failed",elapsed_s=elapsed(),exit_code=127,termination_kind="spawn_error",**environment())
        return 127
    finally:
        for sig,handler in old.items(): signal.signal(sig,handler)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--journal",type=pathlib.Path,required=True)
    subs=parser.add_subparsers(dest="mode",required=True)
    run=subs.add_parser("run")
    run.add_argument("--interval",type=float,default=30)
    run.add_argument("command",nargs=argparse.REMAINDER)
    mark=subs.add_parser("mark"); mark.add_argument("--id",required=True,type=lambda v: str(uuid.UUID(v)))
    mark.add_argument("--event",choices=["started","checkpoint","paused","resumed","finished","failed","interrupted"],required=True)

    mark.add_argument("--elapsed-s",type=float); mark.add_argument("--exit-code",type=int)
    mark.add_argument("--termination-kind",choices=["operator_pause","platform_limit_confirmed","unknown"])
    subs.add_parser("summary")
    args=parser.parse_args()
    if args.mode=="run":
        if not 0.1 <= args.interval <= 3600: parser.error("interval must be in [0.1,3600]")
        if not (args.command[1:] if args.command and args.command[0]=="--" else args.command): parser.error("command required")
        return run_command(args,args.journal)
    if args.mode=="mark":
        if args.elapsed_s is not None and not 0 <= args.elapsed_s <= 31536000: parser.error("elapsed seconds out of range")
        if args.termination_kind=="operator_pause" and args.event!="paused":
            parser.error("operator_pause requires paused event")
        if args.termination_kind in ("platform_limit_confirmed","unknown") and args.event!="interrupted":
            parser.error("interruption reason requires interrupted event")
        write_event(args.journal,args.id,args.event,kind="manual_or_connector",
                    elapsed_s=args.elapsed_s,exit_code=args.exit_code,termination_kind=args.termination_kind,**environment())
    else: summary(args.journal)
    return 0
if __name__=="__main__": sys.exit(main())
