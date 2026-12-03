"""E2-F: real ControlPlane + pinned scheduler + SQLite; controlled executor outcomes.
No Qwen, network, external effects or production grants. The optional P1 case
also reuses the real AgentSession/ReceiptLedger with the established FAKE model.
"""
import json
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

try:
    from openjarvis.scheduler.scheduler import ScheduledTask
except ImportError as exc:
    raise unittest.SkipTest("pinned scheduler source required") from exc
from rightware.control_plane import ControlPlane, Refusal, State, TaskOutcome, TRIAL_COMPARE, failure_outcome
from rightware.scheduling import ScheduledControlPlane, utc
from rightware.text_facade import TextFacade


def timestamp(seconds):
    return utc((datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat())


def fake_builder(*_):
    def never():
        raise AssertionError("unit test must not start a model")
    return never


def verified_fixture_outcome():
    return TaskOutcome(State.RESULTADO_VERIFICADO, TRIAL_COMPARE, "COMPARISON_VERIFIED",
                       True, (), (), 3,
                       ((1, "fixture_read", "OK"), (2, "fixture_read", "OK"), (3, "fixture_compare", "OK")),
                       "NONE", "NONE", "synthetic model text not persisted", 0.0)


class SchedulingBoundary(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "schedules.sqlite3"
        self.calls = []

    def host(self, owner="lab-a", builder=fake_builder, stub=True):
        cp = ScheduledControlPlane(TextFacade(owner_id=owner), path=self.path, owner=owner,
                                   session_factory_builder=builder, enabled=True)
        self.addCleanup(cp.close)
        if stub:
            def execute(cancelled, on_start):
                self.calls.append(owner)
                return verified_fixture_outcome()
            cp._executors[TRIAL_COMPARE] = execute
        return cp

    def once(self, cp):
        value, expires = timestamp(20), timestamp(60)
        state, code = cp.request_schedule("once", value, expires)
        self.assertEqual(state, State.AUTORIZACAO_NECESSARIA)
        tid = cp.approve_schedule(code)
        return ScheduledTask.from_dict(cp._store.get_task(tid)), expires

    def test_default_and_owner_binding(self):
        facade = TextFacade(owner_id="lab-a")
        self.addCleanup(facade.close)
        for owner, enabled, builder in [("lab-a", False, fake_builder), ("lab-b", True, fake_builder),
                                        ("lab-a", True, None), ("real-user", True, fake_builder)]:
            with self.assertRaises(PermissionError):
                ScheduledControlPlane(facade, path=self.path, owner=owner,
                                      session_factory_builder=builder, enabled=enabled)
        plain = ControlPlane(TextFacade())
        self.addCleanup(plain.close)
        self.assertEqual(plain.capabilities, ())
        self.assertFalse(hasattr(plain, "request_schedule"))
        self.assertFalse(self.path.exists())

    def test_codes_are_single_use_and_purpose_bound(self):
        cp = self.host()
        _, code = cp.request_schedule("once", timestamp(20), timestamp(60))
        self.assertIsInstance(cp.authorize_and_run(code), Refusal)
        with self.assertRaises(PermissionError):
            cp.approve_schedule(code)
        _, code = cp.request(TRIAL_COMPARE)
        with self.assertRaises(PermissionError):
            cp.approve_schedule(code)
        task, _ = self.once(cp)
        self.assertEqual(len(cp.list_schedules()), 1)
        self.assertEqual(self.calls, [])
        _, code = cp.request_schedule("once", timestamp(20), timestamp(60))
        with self.assertRaises(PermissionError):
            cp.approve_schedule("invalid")
        with self.assertRaises(PermissionError):
            cp.approve_schedule(code)
        self.assertEqual(cp.schedule_history(task.id), [])

    def test_owner_isolation_and_restart(self):
        a, b = self.host(), self.host("lab-b")
        task, _ = self.once(a)
        self.assertEqual(b.list_schedules(), [])
        for method in (b.schedule_history, b.revoke_schedule, b.pause_schedule, b.resume_schedule):
            with self.assertRaises(PermissionError):
                method(task.id)
        reopened = self.host()
        self.assertEqual([r["id"] for r in reopened.list_schedules()], [task.id])
        with patch("rightware.scheduling.now", return_value=task.next_run):
            self.assertFalse(b._dispatch(task))
            self.assertTrue(reopened._dispatch(task))
            self.assertFalse(a._dispatch(task))
        record = a.schedule_history(task.id)[0]
        evidence = json.loads(record["evidence"])
        self.assertEqual(record["state"], "SIMULATED")
        self.assertTrue(evidence["synthetic_verified"])
        self.assertEqual(evidence["receipts_count"], 3)
        self.assertNotIn("model text", record["evidence"])
        self.assertEqual(self.calls, ["lab-a"])

    def test_revocation_expiry_and_pause(self):
        cp = self.host()
        task, expires = self.once(cp)
        self.assertTrue(cp.pause_schedule(task.id))
        self.assertTrue(cp.resume_schedule(task.id))
        self.assertTrue(cp.revoke_schedule(task.id))
        self.assertFalse(cp.resume_schedule(task.id))
        with patch("rightware.scheduling.now", return_value=task.next_run):
            self.assertFalse(cp._dispatch(task))
        task, expires = self.once(cp)
        with patch("rightware.scheduling.now", return_value=expires):
            self.assertFalse(cp._dispatch(task))
        self.assertEqual(cp._store.get_task(task.id)["status"], "expired")
        self.assertEqual(self.calls, [])

    def test_concurrent_claim(self):
        a, b = self.host(), self.host()
        task, _ = self.once(a)
        barrier = threading.Barrier(2)
        results = []
        def run(cp):
            barrier.wait(timeout=5)
            results.append(cp._dispatch(task))
        with patch("rightware.scheduling.now", return_value=task.next_run):
            workers = [threading.Thread(target=run, args=(cp,)) for cp in (a, b)]
            for worker in workers:
                worker.start()
            for worker in workers:
                worker.join(10)
            self.assertFalse(any(worker.is_alive() for worker in workers))
        self.assertEqual(sorted(results), [False, True])
        self.assertEqual(len(a.schedule_history(task.id)), 1)
        self.assertEqual(self.calls, ["lab-a"])

    def test_revoked_after_claim_before_admission(self):
        cp = self.host()
        task, _ = self.once(cp)
        original = cp._run_authorized
        def interposed(capability, **kwargs):
            self.assertTrue(cp.revoke_schedule(task.id))
            return original(capability, **kwargs)
        with patch.object(cp, "_run_authorized", side_effect=interposed), patch(
                "rightware.scheduling.now", return_value=task.next_run):
            self.assertFalse(cp._dispatch(task))
        self.assertEqual(cp.schedule_history(task.id)[0]["state"], "NOT_STARTED")
        self.assertEqual(cp._store.get_task(task.id)["status"], "cancelled")
        self.assertEqual(self.calls, [])

    def test_interrupted_claim_never_replayed(self):
        cp = self.host()
        task, _ = self.once(cp)
        with cp._tx() as db:
            db.execute("INSERT INTO rw_schedule_occurrence VALUES (?,?,?,'STARTED',NULL)",
                       (task.id, task.next_run, "lab-a"))
        reopened = self.host()
        with patch("rightware.scheduling.now", return_value=task.next_run):
            self.assertFalse(reopened._dispatch(task))
        self.assertEqual(reopened.schedule_history(task.id)[0]["state"], "STARTED")
        self.assertEqual(self.calls, [])

    def test_failed_unknown_cancelled_not_relabelled_success(self):
        cp = self.host()
        for outcome, expected in [
            (failure_outcome(TRIAL_COMPARE, "TEST_FAILURE", 0), "FAILED"),
            (TaskOutcome(State.RESULTADO_DESCONHECIDO, TRIAL_COMPARE, "UNKNOWN", False, None,
                         (), 0, (), "NONE", "NONE", "", 0), "UNKNOWN"),
            (TaskOutcome(State.TAREFA_CANCELADA, TRIAL_COMPARE, "HALTED", False, None,
                         (), 0, (), "CANCELLED", "NONE", "", 0), "CANCELLED")]:
            task, _ = self.once(cp)
            cp._executors[TRIAL_COMPARE] = lambda *_: outcome
            with patch("rightware.scheduling.now", return_value=task.next_run):
                self.assertFalse(cp._dispatch(task))
            self.assertEqual(cp.schedule_history(task.id)[0]["state"], expected)
            self.assertEqual(cp._store.get_task(task.id)["status"], "cancelled")

    def test_existing_worker_dispatches_only_explicitly_started(self):
        cp = self.host()
        _, code = cp.request_schedule("interval", "1", timestamp(15))
        tid = cp.approve_schedule(code)
        self.assertEqual(self.calls, [])
        cp.start_scheduling()
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline and len(cp.schedule_history(tid)) < 2:
            time.sleep(.05)
        cp.revoke_schedule(tid)
        cp._worker.stop()
        records = cp.schedule_history(tid)
        self.assertGreaterEqual(len(records), 2)
        self.assertEqual(len({r["occurrence"] for r in records}), len(records))
        self.assertTrue(all(r["state"] in {"SIMULATED", "NOT_STARTED"} for r in records))


class ExistingReceiptIntegration(unittest.TestCase):
    def test_p1_real_executor_with_fake_model(self):
        # Run only in the full pinned environment; not a stdlib-only acceptance claim.
        try:
            from tests.test_p1_control_plane import FULL, SECURE, CP
            from rightware.agent.session import AgentSession, Budgets
        except ImportError:
            self.skipTest("full pinned P1 dependencies required")
        if CP is None or not SECURE:
            self.skipTest("P1 secure fixture support required")

        def builder(model, ws, ab):
            def make():
                agent = AgentSession(FULL(), "fake", allow={"files"}, confirm=lambda _: None,
                                     receipts=True, file_task="fixture-two-versions-compare",
                                     file_workspace=ws["ws"].workspace,
                                     budgets=Budgets(max_calls=6, deadline_seconds=60), max_turns=6)
                ab["agent"] = agent
                return agent
            return make

        with tempfile.TemporaryDirectory() as tmp:
            cp = ScheduledControlPlane(TextFacade(owner_id="lab-a"), path=Path(tmp) / "test.sqlite3",
                                       owner="lab-a", session_factory_builder=builder, enabled=True)
            try:
                _, code = cp.request_schedule("once", timestamp(20), timestamp(60))
                tid = cp.approve_schedule(code)
                task = ScheduledTask.from_dict(cp._store.get_task(tid))
                with patch("rightware.scheduling.now", return_value=task.next_run):
                    self.assertTrue(cp._dispatch(task))
                record = cp.schedule_history(tid)[0]
                self.assertEqual(record["state"], "SIMULATED")
                evidence = json.loads(record["evidence"])
                self.assertEqual(evidence["executor_state"], "RESULTADO_VERIFICADO")
                self.assertEqual(evidence["receipt_events"], [[1, "fixture_read", "OK"],
                    [2, "fixture_read", "OK"], [3, "fixture_compare", "OK"]])
            finally:
                cp.close()


if __name__ == "__main__":
    unittest.main()
