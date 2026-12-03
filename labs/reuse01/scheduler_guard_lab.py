"""REUSE01-E2: isolated scheduler boundary experiment, NOT product authority.
Run against the pinned OpenJarvis source. Only a transactional synthetic receipt
is emitted; no model, arbitrary callback, user data, network or external action.
"""
from __future__ import annotations

import json
import math
import sqlite3
import tempfile
import threading
import time
import unittest
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from openjarvis.scheduler.scheduler import ScheduledTask, TaskScheduler
from openjarvis.scheduler.store import SchedulerStore


def utc(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


class _Worker(TaskScheduler):
    def __init__(self, store, guard):
        super().__init__(store, poll_interval=0.02)
        self.guard = guard

    def _compute_next_run(self, task):
        value = super()._compute_next_run(task)
        return utc(value) if value else None

    def _execute_task(self, task):
        self.guard.dispatch(task)


class LabGuard:
    """Host-only synthetic API. Never register with the product or model tools."""
    def __init__(self, path):
        self.path = str(path)
        self.store = SchedulerStore(path)
        self.worker = _Worker(self.store, self)
        with self.tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS lab_occurrence ("
                       "task_id TEXT, occurrence TEXT, owner TEXT NOT NULL, "
                       "state TEXT NOT NULL, receipt TEXT, "
                       "PRIMARY KEY(task_id, occurrence))")

    @contextmanager
    def tx(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def approve_synthetic(self, owner, kind, value, expires):
        # This host fixture is not an authentication or production consent flow.
        if owner not in {"lab:a", "lab:b"}:
            raise PermissionError("synthetic owner only")
        expires = utc(expires)
        if expires <= now():
            raise ValueError("expired grant")
        if kind == "once":
            value = utc(value)
        elif kind == "interval":
            seconds = float(value)
            if not math.isfinite(seconds) or not 0.1 <= seconds <= 86400:
                raise ValueError("invalid lab interval")
            value = str(seconds)
        else:
            raise ValueError("only once/interval in this lab")
        return self.worker.create_task("synthetic receipt only", kind, value,
                                       metadata={"owner": owner, "expires": expires,
                                                 "scope": "LAB_RECEIPT_ONLY"})

    @staticmethod
    def _row(db, task_id):
        row = db.execute("SELECT * FROM scheduled_tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        data = dict(row)
        data["metadata"] = json.loads(data["metadata"])
        return data

    @staticmethod
    def _allowed(row, owner=None):
        if not row or not isinstance(row["metadata"], dict):
            return False
        meta = row["metadata"]
        return (meta.get("owner") in {"lab:a", "lab:b"}
                and (owner is None or meta.get("owner") == owner)
                and meta.get("scope") == "LAB_RECEIPT_ONLY")

    @staticmethod
    def _require_owner(owner):
        if owner not in {"lab:a", "lab:b"}:
            raise PermissionError("synthetic owner required")

    def list_owned(self, owner):
        self._require_owner(owner)
        with self.tx() as db:
            rows = [self._row(db, r[0]) for r in db.execute("SELECT id FROM scheduled_tasks")]
            return [r for r in rows if self._allowed(r, owner)]

    def history(self, owner, task_id):
        self._require_owner(owner)
        with self.tx() as db:
            if not self._allowed(self._row(db, task_id), owner):
                raise PermissionError("not owned")
            return [dict(r) for r in db.execute("SELECT * FROM lab_occurrence WHERE task_id=? AND owner=?", (task_id, owner))]

    def change(self, owner, task_id, action):
        self._require_owner(owner)
        with self.tx() as db:
            row = self._row(db, task_id)
            if not self._allowed(row, owner):
                raise PermissionError("not owned")
            status = row["status"]
            if action == "revoke" and status in {"active", "paused"}:
                db.execute("UPDATE scheduled_tasks SET status='cancelled',next_run=NULL WHERE id=?", (task_id,))
            elif action == "pause" and status == "active":
                db.execute("UPDATE scheduled_tasks SET status='paused' WHERE id=?", (task_id,))
            elif action == "resume" and status == "paused" and row["metadata"]["expires"] > now():
                # Preserve the occurrence. No grant resurrection or missed-run policy expansion.
                db.execute("UPDATE scheduled_tasks SET status='active' WHERE id=?", (task_id,))
            else:
                raise PermissionError("invalid transition")

    def dispatch(self, task):
        # The snapshot supplies only identifiers, never authority or executable content.
        with self.tx() as db:
            row = self._row(db, task.id)
            if not self._allowed(row) or row["status"] != "active" or row["next_run"] != task.next_run:
                return False
            if not task.next_run or task.next_run > now():
                return False
            meta = row["metadata"]
            if meta["expires"] <= now():
                db.execute("UPDATE scheduled_tasks SET status='expired',next_run=NULL WHERE id=?", (task.id,))
                return False
            cur = db.execute("INSERT OR IGNORE INTO lab_occurrence VALUES (?,?,?,'CLAIMED',NULL)",
                             (task.id, task.next_run, meta["owner"]))
            if cur.rowcount != 1:
                return False
        # Durable claim precedes execution. A crash here is NOT retried automatically.
        with self.tx() as db:
            row = self._row(db, task.id)
            if (not self._allowed(row, meta["owner"]) or row["status"] != "active"
                    or row["next_run"] != task.next_run or row["metadata"]["expires"] <= now()):
                db.execute("UPDATE lab_occurrence SET state='NOT_STARTED' WHERE task_id=? AND occurrence=?",
                           (task.id, task.next_run))
                return False
            # The ONLY effect is this transactional synthetic record. No real executor.
            receipt = json.dumps({"scope": "LAB_RECEIPT_ONLY", "task": task.id,
                                  "occurrence": task.next_run, "simulation": True})
            db.execute("UPDATE lab_occurrence SET state='SIMULATED',receipt=? WHERE task_id=? AND occurrence=?",
                       (receipt, task.id, task.next_run))
            finished = now()
            current = ScheduledTask.from_dict(row)
            current.last_run = finished
            following = self.worker._compute_next_run(current)
            db.execute("UPDATE scheduled_tasks SET last_run=?,next_run=?,status=? WHERE id=?",
                       (finished, following, "active" if following else "completed", task.id))
        return True

    def close(self):
        self.worker.stop()
        self.store.close()


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "lab.sqlite3"
        self.g = LabGuard(self.path)
        self.exp = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()

    def tearDown(self):
        self.g.close()
        self.tmp.cleanup()

    def due(self, owner="lab:a"):
        return self.g.approve_synthetic(owner, "once", "2000-01-01T10:00:00+02:00", self.exp)

    def test_utc_and_owner(self):
        a, b = self.due(), self.due("lab:b")
        self.assertEqual(a.next_run, "2000-01-01T08:00:00.000000+00:00")
        self.assertEqual([r["id"] for r in self.g.list_owned("lab:a")], [a.id])
        with self.assertRaises(PermissionError):
            self.g.change("lab:a", b.id, "revoke")
        with self.assertRaises(PermissionError):
            self.g.history("lab:a", b.id)
        with self.assertRaises(PermissionError):
            self.g.list_owned(None)
        with self.assertRaises(PermissionError):
            self.g.history(None, b.id)
        with self.assertRaises(ValueError):
            self.g.approve_synthetic("lab:a", "once", "2000-01-01", self.exp)

    def test_revocation_and_pause(self):
        t = self.due()
        self.g.change("lab:a", t.id, "pause")
        self.assertFalse(self.g.dispatch(t))
        self.g.change("lab:a", t.id, "resume")
        self.g.change("lab:a", t.id, "revoke")
        self.assertFalse(self.g.dispatch(t))
        self.assertEqual(self.g.store.get_task(t.id)["status"], "cancelled")
        with self.assertRaises(PermissionError):
            self.g.change("lab:a", t.id, "resume")

    def test_revoke_between_claim_and_effect(self):
        t = self.due()
        original = self.g.tx
        count = 0

        @contextmanager
        def interposed():
            nonlocal count
            count += 1
            if count == 2:
                with original() as db:
                    db.execute("UPDATE scheduled_tasks SET status='cancelled',next_run=NULL WHERE id=?", (t.id,))
            with original() as db:
                yield db

        self.g.tx = interposed
        self.assertFalse(self.g.dispatch(t))
        self.g.tx = original
        record = self.g.history("lab:a", t.id)[0]
        self.assertEqual(record["state"], "NOT_STARTED")
        self.assertIsNone(record["receipt"])
        self.assertEqual(self.g.store.get_task(t.id)["status"], "cancelled")

    def test_expiry(self):
        t = self.due()
        with self.g.tx() as db:
            meta = dict(t.metadata, expires="2000-01-01T00:00:00.000000+00:00")
            db.execute("UPDATE scheduled_tasks SET metadata=? WHERE id=?", (json.dumps(meta), t.id))
        self.assertFalse(self.g.dispatch(t))
        self.assertEqual(self.g.store.get_task(t.id)["status"], "expired")

    def test_concurrent_claim_and_restart(self):
        t = self.due()
        other = LabGuard(self.path)
        try:
            barrier = threading.Barrier(2)
            results = []
            def run(guard):
                barrier.wait()
                results.append(guard.dispatch(t))
            threads = [threading.Thread(target=run, args=(g,)) for g in (self.g, other)]
            for thread in threads: thread.start()
            for thread in threads: thread.join(5)
            self.assertEqual(sorted(results), [False, True])
        finally:
            other.close()
        self.g.close()
        self.g = LabGuard(self.path)
        self.assertFalse(self.g.dispatch(t))
        records = self.g.history("lab:a", t.id)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["state"], "SIMULATED")
        self.assertTrue(json.loads(records[0]["receipt"])["simulation"])
        self.assertEqual(self.g.store.get_run_logs(t.id), [])

    def test_interrupted_claim_not_retried(self):
        t = self.due()
        with self.g.tx() as db:
            db.execute("INSERT INTO lab_occurrence VALUES (?,?,?,'CLAIMED',NULL)", (t.id, t.next_run, "lab:a"))
        self.g.close()
        self.g = LabGuard(self.path)
        self.assertFalse(self.g.dispatch(t))
        self.assertEqual(self.g.history("lab:a", t.id)[0]["state"], "CLAIMED")

    def test_real_upstream_worker_recurs(self):
        t = self.g.approve_synthetic("lab:a", "interval", "0.1", self.exp)
        self.g.worker.start()
        try:
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline and len(self.g.history("lab:a", t.id)) < 2:
                time.sleep(0.02)
            self.g.change("lab:a", t.id, "revoke")
        finally:
            self.g.worker.stop()
        records = self.g.history("lab:a", t.id)
        self.assertGreaterEqual(len(records), 2)
        self.assertEqual(len({r["occurrence"] for r in records}), len(records))
        self.assertTrue(all(r["state"] in {"SIMULATED", "NOT_STARTED"} for r in records))
        self.assertEqual(self.g.store.get_task(t.id)["status"], "cancelled")


if __name__ == "__main__":
    unittest.main(verbosity=2)
