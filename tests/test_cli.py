import json
import os
import pathlib
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from worktelemetry import telemetry
from worktelemetry.summary import summary

ROOT = pathlib.Path(__file__).resolve().parents[1]
TASK = "11111111-1111-4111-8111-111111111111"
RUN = "22222222-2222-4222-8222-222222222222"

def cli(*args):
    return subprocess.run([sys.executable,"-m","worktelemetry",*map(str,args)],
        cwd=ROOT, capture_output=True, text=True, timeout=15)

class WorkTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name)
        self.journal=self.root/"journal.jsonl"
        self.out=self.root/"sanitized"
    def observe(self,*args):
        return cli("observe","--journal",self.journal,*args)
    def export(self):
        return cli("export","--journal",self.journal,"--task-id",TASK,
            "--category","coding","--source","local","--stream","development","--out",self.out)
    def raw(self,event,stamp="2026-01-01T00:00:00Z",**kw):
        with self.journal.open("a") as f:
            f.write(json.dumps(dict(schema=2,id=RUN,event=event,utc=stamp,**kw))+"\n")
    def exported(self):
        return {p.relative_to(self.out):p.read_bytes() for p in self.out.rglob("*.json")}
    def test_success_and_private_output(self):
        proc=self.observe("run","--interval","0.1","--",sys.executable,"-c",
            "import time; print('SYNTHETIC_PRIVATE_TEXT'); time.sleep(.25)")
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertIn("SYNTHETIC_PRIVATE_TEXT",proc.stdout)
        self.assertNotIn("SYNTHETIC_PRIVATE_TEXT",self.journal.read_text())
        self.assertEqual(self.journal.stat().st_mode & 0o777,0o600)
        rows=[json.loads(x) for x in self.journal.read_text().splitlines()]
        self.assertEqual(rows[0]["event"],"started")
        self.assertTrue(any(x["event"]=="heartbeat" for x in rows))
        self.assertEqual(rows[-1]["event"],"finished")
        self.assertEqual(rows[-1]["exit_code"],0)
        self.assertGreaterEqual(rows[-1]["elapsed_s"],.2)
        self.assertEqual(self.export().returncode,0)
        results=summary(self.out)
        self.assertEqual((results["tasks"],results["attempts"]),(1,1))
        self.assertEqual(results["results"][0]["status"],"finished")
        self.assertTrue(all(b"SYNTHETIC_PRIVATE_TEXT" not in v for v in self.exported().values()))
    def test_nonzero_exit(self):
        p=self.observe("run","--",sys.executable,"-c","raise SystemExit(7)")
        self.assertEqual(p.returncode,7)
        self.assertEqual(self.export().returncode,0)
        self.assertEqual(summary(self.out)["results"][0]["exit_code"],7)
        self.assertEqual(summary(self.out)["results"][0]["status"],"failed")
    def test_spawn_error(self):
        p=self.observe("run","--",self.root/"nonexistent-command")
        self.assertEqual(p.returncode,127)
        self.assertEqual(self.export().returncode,0)
        self.assertEqual(summary(self.out)["results"][0]["termination_kind"],"spawn_error")
    def test_child_signal(self):
        p=self.observe("run","--",sys.executable,"-c","import os,signal;os.kill(os.getpid(),signal.SIGTERM)")
        self.assertEqual(p.returncode,143)
        self.assertEqual(self.export().returncode,0)
        r=summary(self.out)["results"][0]
        self.assertEqual((r["status"],r["signal"],r["exit_code"]),("interrupted",15,-15))
    def test_wrapper_signal(self):
        child_ready=self.root/"ready"
        p=subprocess.Popen([sys.executable,"-m","worktelemetry","observe","--journal",str(self.journal),
            "run","--interval","0.1","--",sys.executable,"-c",
            "import pathlib,sys,time;pathlib.Path(sys.argv[1]).touch();time.sleep(30)",str(child_ready)],
            cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline=time.monotonic()+5
            while not child_ready.exists() and p.poll() is None and time.monotonic()<deadline: time.sleep(.02)
            self.assertTrue(child_ready.exists())
            p.send_signal(signal.SIGTERM)
            p.communicate(timeout=5)
            self.assertEqual(p.returncode,143)
        finally:
            if p.poll() is None: p.terminate();p.communicate(timeout=5)
        self.assertEqual(self.export().returncode,0)
        self.assertEqual(summary(self.out)["results"][0]["termination_kind"],"wrapper_signal")
    def test_idempotent_redaction_throttle_and_incomplete(self):
        self.raw("started",label="SYNTHETIC_SECRET",path="/synthetic/private")
        self.raw("heartbeat","2026-01-01T00:00:01Z",elapsed_s=1)
        self.raw("heartbeat","2026-01-01T00:00:02Z",elapsed_s=2)
        self.raw("heartbeat","2026-01-01T00:05:01Z",elapsed_s=301)
        self.raw("checkpoint","2026-01-01T00:05:02Z",checkpoint="SYNTHETIC_SECRET",elapsed_s=302)
        with self.journal.open("a") as f: f.write("{")
        self.assertEqual(self.export().returncode,0)
        a=self.exported()
        self.assertEqual(len(a),4)
        self.assertEqual(self.export().returncode,0)
        self.assertEqual(a,self.exported())
        self.assertNotIn(b"SYNTHETIC_SECRET",b"".join(a.values()))
        self.assertNotIn(b"/synthetic/private",b"".join(a.values()))
        self.assertEqual(summary(self.out)["results"][0]["status"],"unresolved_or_running")
    def test_invalid_export_rejects(self):
        self.raw("started",elapsed_s=-1)
        self.assertNotEqual(self.export().returncode,0)
        self.assertFalse(self.exported())
    def test_local_collision_fails_without_overwrite(self):
        self.raw("started")
        self.assertEqual(self.export().returncode,0)
        path=next(self.out.rglob("*.json"))
        path.write_text("changed")
        self.assertNotEqual(self.export().returncode,0)
        self.assertEqual(path.read_text(),"changed")
    def test_duplicate_event_detected(self):
        self.raw("started")
        self.assertEqual(self.export().returncode,0)
        p=next(self.out.rglob("*.json"))
        p.with_name("duplicate.json").write_bytes(p.read_bytes())
        with self.assertRaisesRegex(ValueError,"duplicate event"): summary(self.out)
    def test_conflicting_streams_detected(self):
        self.raw("started")
        self.assertEqual(self.export().returncode,0)
        e=json.loads(next(self.out.rglob("*.json")).read_text())
        e.update(event_id=str(uuid.uuid4()),stream="testing")
        (self.out/"events"/"other.json").write_text(json.dumps(e))
        with self.assertRaisesRegex(ValueError,"conflicting streams"): summary(self.out)
    def test_manual_checkpoint_and_pause(self):
        for event,extra in [("started",[]),("checkpoint",[]),("paused",["--termination-kind","operator_pause"])]:
            self.assertEqual(self.observe("mark","--id",RUN,"--event",event,*extra).returncode,0)
        self.assertEqual(self.export().returncode,0)
        self.assertEqual(summary(self.out)["results"][0]["status"],"paused")
    def test_invalid_args(self):
        self.assertEqual(self.observe("run","--interval","0","--",sys.executable).returncode,2)
        self.assertEqual(self.observe("run","--").returncode,2)
        self.assertFalse(self.journal.exists())
    def test_allowlist_rejects_free_text(self):
        self.raw("started")
        self.assertEqual(self.export().returncode,0)
        e=json.loads(next(self.out.rglob("*.json")).read_text())
        e["label"]="SYNTHETIC_PRIVATE"
        with self.assertRaises(ValueError): telemetry.validate(e)
