"""Opt-in synthetic scheduling through the existing ControlPlane (E2-F).
No launcher, HTTP/model tool, real inference or external action is enabled here.
Only a trusted host supplying an isolated test executor may instantiate this class.
"""
from __future__ import annotations

import json
import math
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from openjarvis.scheduler.scheduler import ScheduledTask, TaskScheduler
from openjarvis.scheduler.store import SchedulerStore
from rightware.control_plane import ControlPlane, Refusal, State, TaskOutcome, TRIAL_COMPARE

PURPOSE = "synthetic_schedule"
OWNERS = frozenset({"lab-a", "lab-b"})


def utc(value):
    dt = datetime.fromisoformat(value)
    if dt.utcoffset() is None:
        raise ValueError("timezone required")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def now():
    return utc(datetime.now(timezone.utc).isoformat())


class _Store(SchedulerStore):
    def get_due_tasks(self, now_iso):
        return super().get_due_tasks(utc(now_iso))


class _Worker(TaskScheduler):
    def __init__(self, store, host):
        super().__init__(store, poll_interval=1)
        self.host = host

    def _compute_next_run(self, task):
        value = super()._compute_next_run(task)
        return utc(value) if value else None

    def _execute_task(self, task):
        if not self._stop_event.is_set():
            self.host._dispatch(task)

    def stop(self):
        # Pinned stop clears the reference even after a timed-out join.
        thread = self._thread
        super().stop()
        if thread is not None and thread.is_alive():
            self._thread = thread
            raise TimeoutError("worker still running; storage not closed")


class ScheduledControlPlane(ControlPlane):
    """A host-only, synthetic owner-bound specialization, never constructed by default.
    Existing file comparison executor, policy and receipt verifier remain authoritative.
    """

    def __init__(self, facade, *, path, owner, session_factory_builder, enabled=False):
        if (enabled is not True or owner not in OWNERS or getattr(facade, "owner_id", None) != owner
                or not callable(session_factory_builder)):
            raise PermissionError("explicit synthetic host configuration required")
        super().__init__(facade, enable_trial_compare=True, session_factory_builder=session_factory_builder)
        self._owner = owner
        self._path = str(path)
        if self._path == ":memory:" or not self._path:
            raise ValueError("persistent SQLite path required")
        self._store = _Store(path)
        self._worker = _Worker(self._store, self)
        with self._tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS rw_schedule_occurrence ("
                       "task_id TEXT NOT NULL, occurrence TEXT NOT NULL, owner TEXT NOT NULL,"
                       "state TEXT NOT NULL, evidence TEXT, PRIMARY KEY(task_id, occurrence))")

    @contextmanager
    def _tx(self):
        db = sqlite3.connect(self._path, timeout=5)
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

    def request_schedule(self, kind, value, expires):
        """Host command only. The code authorizes this exact immutable plan, not immediate execution."""
        expires = utc(expires)
        if not now() < expires <= utc((datetime.now(timezone.utc) + timedelta(days=1)).isoformat()):
            raise ValueError("synthetic grant must expire within one day")
        if kind == "once":
            value = utc(value)
            if not now() < value < expires:
                raise ValueError("once must be future and before expiry")
        elif kind == "interval":
            seconds = float(value)
            if not math.isfinite(seconds) or not 1 <= seconds <= 86400:
                raise ValueError("invalid interval")
            value = str(seconds)
            if utc((datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()) >= expires:
                raise ValueError("first interval must precede expiry")
        else:
            raise ValueError("only once/interval in synthetic mode")
        scope = (self._owner, kind, value, expires)
        return self._request_pending(TRIAL_COMPARE, purpose=PURPOSE, scope=scope)

    def approve_schedule(self, code):
        pending = self._consume_pending(code, purpose=PURPOSE)
        if pending is None or pending["capability"] != TRIAL_COMPARE:
            raise PermissionError("schedule code invalid")
        owner, kind, value, expires = pending["scope"]
        if owner != self._owner or expires <= now() or (kind == "once" and value <= now()):
            raise PermissionError("scope expired or invalid")
        return self._worker.create_task(TRIAL_COMPARE, kind, value,
            metadata={"owner": owner, "kind": kind, "value": value, "expires": expires,
                      "purpose": PURPOSE}).id

    def _owned(self, db, task_id):
        row = db.execute("SELECT * FROM scheduled_tasks WHERE id=?", (task_id,)).fetchone()
        if row is None:
            return None
        row = dict(row)
        try:
            meta = json.loads(row["metadata"])
        except (TypeError, ValueError):
            return None
        if (not isinstance(meta, dict) or meta.get("owner") != self._owner
                or meta.get("purpose") != PURPOSE or row["prompt"] != TRIAL_COMPARE
                or meta.get("kind") != row["schedule_type"] or meta.get("value") != row["schedule_value"]
                or row["schedule_type"] not in {"once", "interval"}):
            return None
        try:
            if utc(meta["expires"]) != meta["expires"]:
                return None
        except (KeyError, ValueError, TypeError):
            return None
        row["metadata"] = meta
        return row

    def list_schedules(self):
        with self._tx() as db:
            return [row for r in db.execute("SELECT id FROM scheduled_tasks")
                    if (row := self._owned(db, r[0])) is not None]

    def schedule_history(self, task_id):
        with self._tx() as db:
            if self._owned(db, task_id) is None:
                raise PermissionError("not owned")
            return [dict(r) for r in db.execute(
                "SELECT * FROM rw_schedule_occurrence WHERE task_id=? AND owner=? ORDER BY occurrence",
                (task_id, self._owner))]

    def revoke_schedule(self, task_id):
        with self._tx() as db:
            if self._owned(db, task_id) is None:
                raise PermissionError("not owned")
            return db.execute("UPDATE scheduled_tasks SET status='cancelled',next_run=NULL "
                              "WHERE id=? AND status IN ('active','paused')", (task_id,)).rowcount == 1

    def pause_schedule(self, task_id):
        with self._tx() as db:
            row = self._owned(db, task_id)
            if row is None:
                raise PermissionError("not owned")
            if row["status"] != "active" or db.execute(
                    "SELECT 1 FROM rw_schedule_occurrence WHERE task_id=? AND occurrence=?",
                    (task_id, row["next_run"])).fetchone():
                return False
            return db.execute("UPDATE scheduled_tasks SET status='paused' WHERE id=?", (task_id,)).rowcount == 1

    def resume_schedule(self, task_id):
        with self._tx() as db:
            row = self._owned(db, task_id)
            if row is None:
                raise PermissionError("not owned")
            # No implicit catch-up or resurrection of an expired/revoked grant.
            if (row["status"] != "paused" or not row["next_run"]
                    or not now() < row["next_run"] < row["metadata"]["expires"]
                    or db.execute("SELECT 1 FROM rw_schedule_occurrence WHERE task_id=? AND occurrence=?",
                                  (task_id, row["next_run"])).fetchone()):
                return False
            return db.execute("UPDATE scheduled_tasks SET status='active' WHERE id=?", (task_id,)).rowcount == 1

    def _eligible(self, db, task):
        row = self._owned(db, task.id)
        if not row or row["status"] != "active" or row["next_run"] != task.next_run or not task.next_run:
            return None
        try:
            if utc(task.next_run) != task.next_run or task.next_run > now():
                return None
        except (TypeError, ValueError):
            return None
        if row["metadata"]["expires"] <= now():
            db.execute("UPDATE scheduled_tasks SET status='expired',next_run=NULL WHERE id=?", (task.id,))
            return None
        return row

    def _dispatch(self, task):
        key = (task.id, task.next_run, self._owner)
        with self._tx() as db:
            if not self._eligible(db, task):
                return False
            if db.execute("INSERT OR IGNORE INTO rw_schedule_occurrence VALUES (?,?,?,'CLAIMED',NULL)",
                          key).rowcount != 1:
                return False

        admitted = False

        def admit():
            nonlocal admitted
            # Called inside the same ControlPlane execution lock as ordinary tasks.
            with self._tx() as db:
                if not self._eligible(db, task):
                    return False
                changed = db.execute("UPDATE rw_schedule_occurrence SET state='STARTED' "
                                     "WHERE task_id=? AND occurrence=? AND owner=? AND state='CLAIMED'",
                                     key).rowcount == 1
            admitted = changed
            return admitted

        evidence = None
        try:
            result = self._run_authorized(TRIAL_COMPARE, admit=admit)
            if isinstance(result, Refusal):
                state = "UNKNOWN" if admitted else "NOT_STARTED"
            elif type(result) is TaskOutcome and result.capability == TRIAL_COMPARE:
                # Existing TaskEntry/ControlPlane evidence only. No model text or new verification.
                state = {State.RESULTADO_VERIFICADO: "SIMULATED", State.TAREFA_CANCELADA: "CANCELLED",
                         State.EXECUCAO_FALHADA: "FAILED"}.get(result.state, "UNKNOWN")
                evidence = json.dumps({"executor_state": result.state.value,
                                       "synthetic_verified": result.verified,
                                       "receipts_count": result.receipts_count,
                                       "receipt_events": result.receipt_events})
            else:
                state = "UNKNOWN"
        except Exception:
            state = "UNKNOWN"
        with self._tx() as db:
            db.execute("UPDATE rw_schedule_occurrence SET state=?,evidence=? "
                       "WHERE task_id=? AND occurrence=? AND owner=? AND state IN ('CLAIMED','STARTED')",
                       (state, evidence, *key))
            row = self._owned(db, task.id)
            if row and row["status"] == "active" and row["next_run"] == task.next_run:
                current = ScheduledTask.from_dict(row)
                current.last_run = now()
                following = self._worker._compute_next_run(current) if state == "SIMULATED" else None
                if following and following >= row["metadata"]["expires"]:
                    following = None
                status = "active" if following else ("completed" if state == "SIMULATED" else "cancelled")
                db.execute("UPDATE scheduled_tasks SET last_run=?,next_run=?,status=? WHERE id=?",
                           (current.last_run, following, status, task.id))
        return state == "SIMULATED"

    def start_scheduling(self):
        self._worker.start()

    def close(self):
        self._worker.stop()
        self._store.close()
        super().close()
