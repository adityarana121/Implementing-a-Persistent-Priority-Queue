
import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

from module import (
    PersistentPriorityQueue,
    PriorityQueueItem,
    PriorityQueueEmptyError,
    ItemNotFoundError,
    SQLiteStorage,
    PostgreSQLStorage,
)


class TestPersistentPriorityQueueSQLite(unittest.TestCase):
    """Tests PersistentPriorityQueue using SQLite file-backed storage."""

    def setUp(self):
        # Create a temporary database file for each test case
        self.temp_db_fd, self.temp_db_path = tempfile.mkstemp(suffix=".db")
        self.pq = PersistentPriorityQueue(backend="sqlite", db_path=self.temp_db_path)

    def tearDown(self):
        self.pq.close()
        try:
            os.close(self.temp_db_fd)
            if os.path.exists(self.temp_db_path):
                os.remove(self.temp_db_path)
        except OSError:
            pass

    def test_insert_and_is_empty(self):
        self.assertTrue(self.pq.is_empty())
        self.assertEqual(len(self.pq), 0)

        item = self.pq.insert("job-1", priority=10.0, payload={"task": "send_email"})
        self.assertFalse(self.pq.is_empty())
        self.assertEqual(len(self.pq), 1)
        self.assertEqual(item.item_id, "job-1")
        self.assertEqual(item.priority, 10.0)
        self.assertEqual(item.payload, {"task": "send_email"})

    def test_extract_min(self):
        self.pq.insert("job-low", priority=100.0)
        self.pq.insert("job-high", priority=1.0)
        self.pq.insert("job-med", priority=50.0)

        extracted = self.pq.extract_min()
        self.assertEqual(extracted.item_id, "job-high")
        self.assertEqual(extracted.priority, 1.0)
        self.assertEqual(len(self.pq), 2)

        self.assertEqual(self.pq.extract_min().item_id, "job-med")
        self.assertEqual(self.pq.extract_min().item_id, "job-low")
        self.assertTrue(self.pq.is_empty())

    def test_extract_max(self):
        self.pq.insert("job-low", priority=10.0)
        self.pq.insert("job-high", priority=99.0)
        self.pq.insert("job-med", priority=50.0)

        extracted = self.pq.extract_max()
        self.assertEqual(extracted.item_id, "job-high")
        self.assertEqual(extracted.priority, 99.0)
        self.assertEqual(len(self.pq), 2)

        self.assertEqual(self.pq.extract_max().item_id, "job-med")
        self.assertEqual(self.pq.extract_max().item_id, "job-low")
        self.assertTrue(self.pq.is_empty())

    def test_peek(self):
        self.pq.insert("task-a", priority=5.0)
        self.pq.insert("task-b", priority=1.0)
        self.pq.insert("task-c", priority=10.0)

        peek_min = self.pq.peek_min()
        self.assertEqual(peek_min.item_id, "task-b")
        self.assertEqual(len(self.pq), 3)  # Size should not change

        peek_max = self.pq.peek_max()
        self.assertEqual(peek_max.item_id, "task-c")
        self.assertEqual(len(self.pq), 3)

    def test_update_priority(self):
        self.pq.insert("task-1", priority=10.0)
        self.pq.insert("task-2", priority=20.0)

        # Lower priority of task-2 to 1.0 -> should become min
        self.pq.update("task-2", new_priority=1.0)
        self.assertEqual(self.pq.peek_min().item_id, "task-2")

        # Raise priority of task-2 to 50.0 -> task-1 should become min
        self.pq.update("task-2", new_priority=50.0)
        self.assertEqual(self.pq.peek_min().item_id, "task-1")

    def test_update_non_existent_raises_error(self):
        with self.assertRaises(ItemNotFoundError):
            self.pq.update("non-existent-id", new_priority=5.0)

    def test_delete(self):
        self.pq.insert("task-1", priority=10.0)
        self.pq.insert("task-2", priority=20.0)

        deleted = self.pq.delete("task-1")
        self.assertTrue(deleted)
        self.assertEqual(len(self.pq), 1)
        self.assertEqual(self.pq.peek_min().item_id, "task-2")

        # Deleting non-existent returns False
        self.assertFalse(self.pq.delete("non-existent-id"))

    def test_empty_extract_and_peek_raise_error(self):
        with self.assertRaises(PriorityQueueEmptyError):
            self.pq.extract_min()

        with self.assertRaises(PriorityQueueEmptyError):
            self.pq.extract_max()

        with self.assertRaises(PriorityQueueEmptyError):
            self.pq.peek_min()

    def test_persistence_across_process_restarts(self):
        """Verifies state is preserved when database connection is closed and reopened."""
        self.pq.insert("persisted-1", priority=5.0, payload={"value": 42})
        self.pq.insert("persisted-2", priority=2.0, payload={"value": 99})
        self.pq.close()

        # Re-open connection using the same database file path
        reopened_pq = PersistentPriorityQueue(backend="sqlite", db_path=self.temp_db_path)
        self.assertEqual(len(reopened_pq), 2)
        
        extracted = reopened_pq.extract_min()
        self.assertEqual(extracted.item_id, "persisted-2")
        self.assertEqual(extracted.payload, {"value": 99})
        
        reopened_pq.close()

    def test_tuple_unpacking(self):
        """Verifies items can be unpacked as (item_id, priority, payload)."""
        self.pq.insert("item-x", priority=7.5, payload="data")
        item = self.pq.peek_min()
        item_id, priority, payload = item
        self.assertEqual(item_id, "item-x")
        self.assertEqual(priority, 7.5)
        self.assertEqual(payload, "data")


class TestPostgreSQLStorageMocked(unittest.TestCase):
    """Mock-based unit tests for PostgreSQLStorage methods."""

    def setUp(self):
        self.mock_conn = MagicMock()
        self.mock_cur = MagicMock()
        self.mock_conn.cursor.return_value.__enter__.return_value = self.mock_cur

    def test_insert(self):
        storage = PostgreSQLStorage(table_name="test_pq", conn=self.mock_conn)
        storage.insert("pg-1", 3.14, {"meta": "test"})
        
        self.assertTrue(self.mock_cur.execute.called)
        self.mock_conn.commit.assert_called()

    def test_extract_min(self):
        storage = PostgreSQLStorage(table_name="test_pq", conn=self.mock_conn)
        self.mock_cur.fetchone.return_value = ("pg-1", 3.14, '{"meta": "test"}', "2026-08-25T10:00:00Z")
        
        extracted = storage.extract_min()
        self.assertEqual(extracted.item_id, "pg-1")
        self.assertEqual(extracted.priority, 3.14)
        self.assertEqual(extracted.payload, {"meta": "test"})

    def test_is_empty(self):
        storage = PostgreSQLStorage(table_name="test_pq", conn=self.mock_conn)
        self.mock_cur.fetchone.return_value = None
        self.assertTrue(storage.is_empty())

        self.mock_cur.fetchone.return_value = (1,)
        self.assertFalse(storage.is_empty())


if __name__ == "__main__":
    unittest.main()
