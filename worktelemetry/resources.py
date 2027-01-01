"""Read numeric-only Linux observations. No host names, process IDs, or paths are exported."""
import math
import os
import pathlib
import sys
try:
    import resource
except ImportError:
    resource = None


def read_text(path):
    try:
        return path.read_text().strip()
    except (OSError, UnicodeError):
        return None


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) and parsed >= 0 else None
    except (ValueError, TypeError):
        return None


def integer(value):
    try:
        parsed = int(value)
        return parsed if parsed >= 0 else None
    except (ValueError, TypeError):
        return None


def put(fields, key, value):
    if value is not None:
        fields[key] = value


def environment():
    """Only observations, never a sandbox lifetime or platform limit claim."""
    if not sys.platform.startswith("linux"):
        return {}
    fields = {}
    raw = read_text(pathlib.Path("/proc/uptime"))
    if raw:
        put(fields, "system_uptime_s", number(raw.split()[0]))
    # cgroup v2 only. Verify this process belongs to the resolved group; otherwise omit.
    raw = read_text(pathlib.Path("/proc/self/cgroup"))
    if not raw:
        return fields
    relative = next((line[3:] for line in raw.splitlines() if line.startswith("0::")), None)
    if relative is None:
        return fields
    try:
        root = pathlib.Path("/sys/fs/cgroup").resolve()
        group = (root / relative.lstrip("/")).resolve()
        if not group.is_relative_to(root):
            return fields
        if str(os.getpid()) not in (read_text(group / "cgroup.procs") or "").split():
            return fields
    except OSError:
        return fields
    for name, key in (("memory.current","cgroup_memory_current_bytes"),("memory.max","cgroup_memory_limit_bytes")):
        put(fields,key,integer(read_text(group/name)))
    quota = (read_text(group/"cpu.max") or "").split()
    if len(quota)==2:
        q,p = map(integer,quota)
        if q is not None and p:
            put(fields,"cgroup_cpu_quota_cores",q/p)
    oom = (read_text(group/"memory.events") or "").splitlines()
    for row in oom:
        values=row.split()
        if len(values)==2 and values[0]=="oom_kill":
            put(fields,"cgroup_oom_kill_count",integer(values[1]))
    return fields


def children_usage():
    if resource is None:
        return None
    try:
        return resource.getrusage(resource.RUSAGE_CHILDREN)
    except OSError:
        return None


def terminal_usage(before):
    """CPU of reaped children (and their waited descendants); Linux ru_maxrss is largest child peak."""
    after=children_usage()
    if before is None or after is None:
        return {}
    fields={}
    for attr,key in (("ru_utime","cpu_user_s"),("ru_stime","cpu_system_s")):
        delta=getattr(after,attr)-getattr(before,attr)
        if delta>=0:
            put(fields,key,round(delta,6))
    # A wrapper invokes exactly one workload; if it had previously reaped children, peak cannot be isolated.
    if sys.platform.startswith("linux") and before.ru_maxrss==0 and after.ru_maxrss>0:
        fields["child_peak_rss_bytes"]=after.ru_maxrss*1024
    return fields
