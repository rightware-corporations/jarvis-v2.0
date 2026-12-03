"""REUSE01-C3: exact MemoryStore, disposable SQLite, no model or user data."""
import tempfile
import unittest
from pathlib import Path
from rightware.memory.store import MemoryStore


class MemoryStoreProbe(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="jrv-c3-")
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "memory.sqlite3"
        self.s = MemoryStore(self.db)

    def add(self, owner="lab:a", topic="currency", content="value"):
        return self.s.add(owner, "preferencia", topic, content, {})[0]

    def test_persistence_and_supersession(self):
        a = self.add(content="first")
        b = self.add(content="second")
        s = MemoryStore(self.db)
        self.assertEqual([m.id for m in s.active("lab:a")], [b.id])
        self.assertEqual(s.get("lab:a", a.id).superseded_by, b.id)

    def test_delete_four_versions_and_reopen(self):
        history = [self.add(content=str(i)) for i in range(4)]
        self.assertTrue(self.s.delete("lab:a", history[-1].id))
        reopened = MemoryStore(self.db)
        for m in history:
            self.assertIsNone(reopened.get("lab:a", m.id))
        self.assertFalse(reopened.delete("lab:a", history[-1].id))
        self.assertEqual(reopened.events("lab:a")[-1][1:], (history[-1].id, "deleted"))

    def test_foreign_owner_and_unrelated_survive(self):
        a = self.add()
        b = self.add(owner="lab:b")
        c = self.add(topic="other")
        self.assertFalse(self.s.delete("lab:b", a.id))
        self.assertIsNone(self.s.update("lab:b", a.id, "no", {}))
        self.assertTrue(self.s.delete("lab:a", a.id))
        self.assertEqual([m.id for m in self.s.active("lab:a")], [c.id])
        self.assertEqual([m.id for m in self.s.active("lab:b")], [b.id])

    def test_cycle_terminates(self):
        a = self.add(content="first")
        b = self.add(content="second")
        with self.s._conn() as c:
            c.execute("UPDATE memories SET superseded_by=? WHERE id=?", (a.id, b.id))
        self.assertTrue(self.s.delete("lab:a", b.id))
        self.assertIsNone(self.s.get("lab:a", a.id))
        self.assertIsNone(self.s.get("lab:a", b.id))

    def test_corrupt_cross_owner_link_does_not_delete_foreign_row(self):
        a = self.add()
        b = self.add(owner="lab:b")
        with self.s._conn() as c:
            c.execute("UPDATE memories SET superseded_by=? WHERE id=?", (a.id, b.id))
        self.assertTrue(self.s.delete("lab:a", a.id))
        self.assertIsNotNone(self.s.get("lab:b", b.id))

    def test_correction_keeps_id_and_provenance(self):
        a = self.add()
        b = self.s.update("lab:a", a.id, "corrected", {"source": "synthetic"})
        self.assertEqual((a.id, b.content), (b.id, "corrected"))
        self.assertEqual(b.provenance["corrections"], [{"source": "synthetic"}])

    def test_delete_event_carries_no_content(self):
        a = self.add(content="synthetic confidential value")
        self.assertTrue(self.s.delete("lab:a", a.id))
        self.assertTrue(all(len(event) == 3 for event in self.s.events("lab:a")))
        self.assertNotIn(a.content, repr(self.s.events("lab:a")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
