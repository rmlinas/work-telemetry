#!/usr/bin/env python3
"""Export strictly allowlisted, local-only observations."""
import argparse, datetime as dt, json, os, pathlib, re, tempfile, uuid
CATEGORIES={"coding","research","file","connector","setup","other"}
SOURCES={"agent","cloud","local"}
STREAMS={"development","testing","operations","research","other"}
EVENTS={"started","heartbeat","checkpoint","paused","resumed","finished","failed","interrupted"}
ALLOWED={"checkpoint_sha","stream","schema","event_id","task_id","attempt_id","utc","category","source","event","elapsed_s","exit_code","signal","checkpoint_no"}
MEASUREMENTS = {
    "cpu_user_s": (int,float), "cpu_system_s": (int,float), "child_peak_rss_bytes": (int,),
    "system_uptime_s": (int,float), "logical_cpus": (int,),
    "cgroup_memory_current_bytes": (int,), "cgroup_memory_limit_bytes": (int,),
    "cgroup_cpu_quota_cores": (int,float), "cgroup_oom_kill_count": (int,), "cgroup_oom_kill_delta": (int,),
}
TERMINATIONS = {
    "exit":{"finished","failed"}, "signal":{"interrupted"}, "wrapper_signal":{"interrupted"},
    "spawn_error":{"failed"}, "operator_pause":{"paused"},
    "platform_limit_confirmed":{"interrupted"}, "unknown":{"interrupted"},
}
ALLOWED |= set(MEASUREMENTS) | {"termination_kind"}
NS=uuid.UUID("34fc085d-4c67-4c3b-8dd1-3961ac04ac52")
def canonical(e):
    return json.dumps(e,ensure_ascii=True,sort_keys=True,indent=2)+"\n"
def uid(v):
    if not isinstance(v,str) or str(uuid.UUID(v))!=v: raise ValueError("invalid UUID")
def validate(e):
    if not isinstance(e,dict) or set(e)-ALLOWED or type(e.get("schema")) is not int or e["schema"] not in (1,2): raise ValueError("unexpected field or schema")
    if e["schema"]==2 and e.get("stream") not in STREAMS: raise ValueError("stream")
    if e["schema"]==1 and "stream" in e: raise ValueError("legacy schema cannot have stream")
    required = {"schema","task_id","attempt_id","event_id","category","source","event","utc"}
    if not required <= set(e): raise ValueError("required field missing")
    for k in ("task_id","attempt_id","event_id"): uid(e[k])
    if e["category"] not in CATEGORIES or e["source"] not in SOURCES or e["event"] not in EVENTS: raise ValueError("enum")
    d=dt.datetime.fromisoformat(e["utc"].replace("Z","+00:00"))
    if d.tzinfo is None or d.utcoffset()!=dt.timedelta(0): raise ValueError("UTC required")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z|\+00:00)",e["utc"]): raise ValueError("timestamp")
    if "checkpoint_sha" in e and (e["schema"]!=2 or e["event"]!="checkpoint" or not isinstance(e["checkpoint_sha"],str) or not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",e["checkpoint_sha"])): raise ValueError("checkpoint_sha")
    for k in ("exit_code","signal","checkpoint_no"):
        if k in e and (type(e[k]) is not int or abs(e[k])>1000000000): raise ValueError(k)
    if "elapsed_s" in e and (type(e["elapsed_s"]) not in (int,float) or not 0<=e["elapsed_s"]<=31536000): raise ValueError("elapsed")
    for k, types in MEASUREMENTS.items():
        if k not in e: continue
        v=e[k]
        maximum=(1<<63)-1 if types==(int,) else 1e15
        if e["schema"]!=2 or type(v) not in types or not 0<=v<=maximum:
            raise ValueError(k)
        if k in {"logical_cpus","cgroup_cpu_quota_cores","child_peak_rss_bytes"} and v<=0:
            raise ValueError(k)
        if k in {"cpu_user_s","cpu_system_s","child_peak_rss_bytes","cgroup_oom_kill_delta"} and e["event"] not in {"finished","failed","interrupted"}:
            raise ValueError(k+" requires terminal observation")
    if "termination_kind" in e:
        kind=e["termination_kind"]
        if e["schema"]!=2 or not isinstance(kind,str) or kind not in TERMINATIONS or e["event"] not in TERMINATIONS[kind]:
            raise ValueError("termination_kind")
        if kind in {"signal","wrapper_signal"} and (type(e.get("signal")) is not int or not 1<=e["signal"]<=255):
            raise ValueError("measured signal required")
        if kind=="exit" and (type(e.get("exit_code")) is not int or e["exit_code"]<0 or (e["exit_code"]==0)!=(e["event"]=="finished")):
            raise ValueError("measured exit required")
    return e
def export(path,task,category,source,stream):
    uid(task);
    if category not in CATEGORIES or source not in SOURCES or stream not in STREAMS: raise ValueError("invalid export classification")
    seen=set(); heartbeat={}; checkpoint={}
    with path.open(encoding="utf-8") as lines:
        for index,line in enumerate(lines,1):
            try: raw=json.loads(line)
            except ValueError: continue # abrupt termination may leave an incomplete last record
            if not isinstance(raw,dict) or raw.get("event") not in EVENTS: continue
            if raw.get("schema") not in (1,2): raise ValueError("unknown journal schema")
            run_id=str(uuid.UUID(raw["id"]))
            attempt=str(uuid.uuid5(NS,task+":"+run_id))
            stamp=dt.datetime.fromisoformat(raw["utc"].replace("Z","+00:00"))
            if stamp.tzinfo is None: raise ValueError("timezone missing")
            stamp=stamp.astimezone(dt.timezone.utc)
            if raw["event"]=="heartbeat":
                if attempt in heartbeat and (stamp-heartbeat[attempt]).total_seconds()<300: continue
                heartbeat[attempt]=stamp
            key=str(uuid.uuid5(NS,attempt+":"+str(index)+":"+stamp.isoformat()+":"+raw["event"]))
            if key in seen: continue
            seen.add(key)
            e={"schema":2,"stream":stream,"event_id":key,"task_id":task,"attempt_id":attempt,"utc":stamp.isoformat(),
                "category":category,"source":source,"event":raw["event"]}
            for k in ("elapsed_s","exit_code","signal") + (("termination_kind",*MEASUREMENTS) if raw.get("schema")==2 else ()):
                if raw.get(k) is not None:e[k]=raw[k]
            if e["event"]=="checkpoint":
                checkpoint[attempt]=checkpoint.get(attempt,0)+1
                e["checkpoint_no"]=checkpoint[attempt]
            yield validate(e) # discards all labels, commands, checkpoint contents, paths, errors
def rel(e):
    return "events/"+(e["stream"]+"/" if e["schema"]==2 else "")+e["utc"][:10].replace("-","/")+"/"+e["event_id"]+".json"
def write_local(dst, content):
    """Create once, atomically, without replacing an existing observation."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=dst.parent, delete=False) as f:
        f.write(content)
        f.flush()
        os.fsync(f.fileno())
        pending = pathlib.Path(f.name)
    try:
        try: os.link(pending, dst)
        except FileExistsError:
            if dst.is_symlink() or dst.read_text(encoding="utf-8") != content: raise ValueError("local collision")
    finally: pending.unlink()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--journal",type=pathlib.Path,required=True)
    p.add_argument("--task-id",required=True)
    p.add_argument("--category",choices=sorted(CATEGORIES),required=True)
    p.add_argument("--source",choices=sorted(SOURCES),required=True)
    p.add_argument("--stream",choices=sorted(STREAMS),required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    a=p.parse_args()
    count=0
    for e in export(a.journal,a.task_id,a.category,a.source,a.stream):
        dst=a.out/rel(e)
        write_local(dst, canonical(e))
        count+=1
    print(f"Sanitized events: {count}; local export only")
if __name__=="__main__": main()
