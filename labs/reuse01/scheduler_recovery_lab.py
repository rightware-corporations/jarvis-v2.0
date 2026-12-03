"""E2-C/D/E: isolated crash recovery, not a product authorization path."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from contextlib import contextmanager

from scheduler_guard_lab import LabGuard, GuardTests, utc
from openjarvis.scheduler.store import SchedulerStore
from openjarvis.scheduler.scheduler import ScheduledTask


class CanonicalStore(SchedulerStore):
    def get_due_tasks(self, now_iso):
        # Upstream uses lexical SQLite comparison. Normalize the query too.
        return super().get_due_tasks(utc(now_iso))


class RecoveryLab(LabGuard):
    def __init__(self, path):
        super().__init__(path)
        self.store.close()
        self.store = CanonicalStore(path)
        self.worker._store = self.store

    def abandon_unknown_offline(self, owner, task_id, occurrence):
        """Lab-only: caller must have independently stopped/reaped all workers.

        Never retry an uncertain effect. Do not label it failed or successful.
        Product use would require a durable worker-fencing/authority contract.
        """
        self._require_owner(owner)
        occurrence = utc(occurrence)
        with self.tx() as db:
            row = self._row(db, task_id)
            if not self._allowed(row, owner):
                raise PermissionError("not owned")
            changed = db.execute(
                "UPDATE lab_occurrence SET state='UNKNOWN' WHERE task_id=? AND occurrence=? "
                "AND owner=? AND state='CLAIMED'", (task_id, occurrence, owner)).rowcount
            if changed != 1:
                return False
            # Do not overwrite a revoked/completed schedule or a different occurrence.
            db.execute("UPDATE scheduled_tasks SET status='cancelled',next_run=NULL "
                       "WHERE id=? AND next_run=? AND status IN ('active','paused')",
                       (task_id, occurrence))
            return True


def crash_after_claim(path, task_id):
    guard = RecoveryLab(path)
    task = ScheduledTask.from_dict(guard.store.get_task(task_id))
    original = guard.tx

    @contextmanager
    def crash_tx():
        with original() as db:
            yield db
        os._exit(71)  # real process exit AFTER durable transaction, BEFORE effect

    guard.tx = crash_tx
    guard.dispatch(task)
    raise AssertionError("expected crash")


class RecoveryTests(GuardTests):
    def setUp(self):
        super().setUp()
        self.g.close()
        self.g = RecoveryLab(self.path)

    def test_canonical_due_query(self):
        t = self.g.approve_synthetic("lab:a", "once", "2000-01-01T08:00:00+00:00", self.exp)
        # Reproduce stock lexical error at exactly a whole-second boundary.
        stock = SchedulerStore(self.path)
        try:
            self.assertEqual(stock.get_due_tasks("2000-01-01T08:00:00+00:00"), [])
        finally:
            stock.close()
        self.assertEqual([r["id"] for r in self.g.store.get_due_tasks("2000-01-01T08:00:00+00:00")], [t.id])
        self.assertEqual(self.g.store.get_due_tasks("2000-01-01T07:59:59.999999+00:00"), [])

    def test_process_crash_reopen_abandon(self):
        t = self.due()
        self.g.close()
        result = subprocess.run([sys.executable, __file__, "--crash", str(self.path), t.id], timeout=10)
        self.g = RecoveryLab(self.path)
        self.assertEqual(result.returncode, 71)
        self.assertEqual(self.g.history("lab:a", t.id)[0]["state"], "CLAIMED")
        self.assertFalse(self.g.dispatch(t))
        with self.assertRaises(PermissionError):
            self.g.abandon_unknown_offline("lab:b", t.id, t.next_run)
        self.assertTrue(self.g.abandon_unknown_offline("lab:a", t.id, t.next_run))
        self.assertFalse(self.g.abandon_unknown_offline("lab:a", t.id, t.next_run))
        self.g.close()
        self.g = RecoveryLab(self.path)
        self.assertFalse(self.g.dispatch(t))
        self.assertEqual(self.g.store.get_task(t.id)["status"], "cancelled")
        record = self.g.history("lab:a", t.id)[0]
        self.assertEqual(record["state"], "UNKNOWN")
        self.assertIsNone(record["receipt"])

    def test_abandon_cannot_overwrite_simulated_or_revoked(self):
        t = self.due()
        self.assertTrue(self.g.dispatch(t))
        self.assertFalse(self.g.abandon_unknown_offline("lab:a", t.id, t.next_run))
        self.assertEqual(self.g.history("lab:a", t.id)[0]["state"], "SIMULATED")
        t = self.due()
        with self.g.tx() as db:
            db.execute("INSERT INTO lab_occurrence VALUES (?,?,?,'CLAIMED',NULL)", (t.id, t.next_run, "lab:a"))
        self.g.change("lab:a", t.id, "revoke")
        self.assertTrue(self.g.abandon_unknown_offline("lab:a", t.id, t.next_run))
        self.assertEqual(self.g.store.get_task(t.id)["status"], "cancelled")


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--crash":
        crash_after_claim(*sys.argv[2:])
    else:
        unittest.main(verbosity=2, defaultTest="RecoveryTests")
