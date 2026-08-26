import os
import json
import sqlite3
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timezone

# Try importing PostgreSQL adapters (psycopg2 or psycopg)
HAS_POSTGRES = False
try:
    import psycopg2
    import psycopg2.extras
    HAS_POSTGRES = True
    PG_DRIVER = 'psycopg2'
except ImportError:
    try:
        import psycopg
        HAS_POSTGRES = True
        PG_DRIVER = 'psycopg'
    except ImportError:
        HAS_POSTGRES = False
        PG_DRIVER = None


class PriorityQueueEmptyError(Exception):
    """Raised when an operation is performed on an empty priority queue."""
    pass


class ItemNotFoundError(Exception):
    """Raised when a specific item ID is not found in the priority queue."""
    pass


@dataclass
class PriorityQueueItem:
    """Represents an item stored inside the persistent priority queue."""
    item_id: str
    priority: float
    payload: Optional[Union[Dict, List, str, int, float, bool]] = None
    created_at: Optional[str] = None

    def __iter__(self):
        """Allows unpacking as (item_id, priority, payload)."""
        return iter((self.item_id, self.priority, self.payload))

    def __getitem__(self, index: int):
        tup = (self.item_id, self.priority, self.payload)
        return tup[index]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class StorageBackend:
    """Abstract storage interface for persistent priority queue engines."""
    
    def insert(self, item_id: str, priority: float, payload: Any = None) -> PriorityQueueItem:
        raise NotImplementedError

    def extract_min(self) -> PriorityQueueItem:
        raise NotImplementedError

    def extract_max(self) -> PriorityQueueItem:
        raise NotImplementedError

    def peek(self, mode: str = "min") -> PriorityQueueItem:
        raise NotImplementedError

    def update(self, item_id: str, new_priority: float) -> bool:
        raise NotImplementedError

    def delete(self, item_id: str) -> bool:
        raise NotImplementedError

    def is_empty(self) -> bool:
        raise NotImplementedError

    def size(self) -> int:
        raise NotImplementedError

    def get(self, item_id: str) -> Optional[PriorityQueueItem]:
        raise NotImplementedError

    def clear(self) -> int:
        raise NotImplementedError

    def close(self):
        pass


class PostgreSQLStorage(StorageBackend):
    """
    PostgreSQL-backed Persistent Priority Queue Storage Engine.
    
    Uses indexed tables, transactional locks (FOR UPDATE SKIP LOCKED),
    JSONB payloads, and millisecond timestamp tie-breaking.
    """

    def __init__(
        self,
        table_name: str = "priority_queue",
        dbname: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        host: Optional[str] = None,
        port: Optional[Union[int, str]] = None,
        dsn: Optional[str] = None,
        conn: Optional[Any] = None
    ):
        self.table_name = table_name
        
        # Build connection parameters from environment or explicit arguments
        if conn is not None:
            self.conn = conn
            self._external_conn = True
        else:
            self._external_conn = False
            dsn_val = dsn or os.environ.get("DATABASE_URL")
            if dsn_val:
                if PG_DRIVER == 'psycopg2':
                    self.conn = psycopg2.connect(dsn_val)
                elif PG_DRIVER == 'psycopg':
                    self.conn = psycopg.connect(dsn_val)
                else:
                    raise ImportError("Neither 'psycopg2' nor 'psycopg' is installed in Python environment.")
            else:
                db_name = dbname or os.environ.get("PGDATABASE", "postgres")
                db_user = user or os.environ.get("PGUSER", "postgres")
                db_pass = password or os.environ.get("PGPASSWORD", "postgres")
                db_host = host or os.environ.get("PGHOST", "localhost")
                db_port = port or os.environ.get("PGPORT", 5432)

                if PG_DRIVER == 'psycopg2':
                    self.conn = psycopg2.connect(
                        dbname=db_name,
                        user=db_user,
                        password=db_pass,
                        host=db_host,
                        port=db_port
                    )
                elif PG_DRIVER == 'psycopg':
                    self.conn = psycopg.connect(
                        dbname=db_name,
                        user=db_user,
                        password=db_pass,
                        host=db_host,
                        port=db_port
                    )
                else:
                    raise ImportError("Neither 'psycopg2' nor 'psycopg' is installed.")

        self.conn.autocommit = False
        self._init_schema()

    def _init_schema(self):
        """Creates the table and indexes if they do not exist."""
        with self.conn.cursor() as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    item_id VARCHAR(255) PRIMARY KEY,
                    priority DOUBLE PRECISION NOT NULL,
                    payload JSONB,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
                );
            """)
            # B-Tree index for O(log N) min/max ordering and tie-breaking
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_min_priority 
                ON {self.table_name} (priority ASC, created_at ASC);
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_max_priority 
                ON {self.table_name} (priority DESC, created_at ASC);
            """)
        self.conn.commit()

    def insert(self, item_id: str, priority: float, payload: Any = None) -> PriorityQueueItem:
        """Inserts an item or updates priority/payload if item_id exists (UPSERT)."""
        created_at_str = datetime.now(timezone.utc).isoformat()
        payload_json = json.dumps(payload) if payload is not None else None

        with self.conn.cursor() as cur:
            cur.execute(f"""
                INSERT INTO {self.table_name} (item_id, priority, payload, created_at)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (item_id) DO UPDATE 
                SET priority = EXCLUDED.priority,
                    payload = EXCLUDED.payload;
            """, (item_id, float(priority), payload_json, created_at_str))
        self.conn.commit()

        return PriorityQueueItem(
            item_id=str(item_id),
            priority=float(priority),
            payload=payload,
            created_at=created_at_str
        )

    def extract_min(self) -> PriorityQueueItem:
        """Extracts and removes the item with the minimum priority key."""
        return self._extract_by_order("ASC")

    def extract_max(self) -> PriorityQueueItem:
        """Extracts and removes the item with the maximum priority key."""
        return self._extract_by_order("DESC")

    def _extract_by_order(self, order: str) -> PriorityQueueItem:
        with self.conn.cursor() as cur:
            # FOR UPDATE SKIP LOCKED ensures multi-threaded / multi-process safety
            cur.execute(f"""
                SELECT item_id, priority, payload, created_at 
                FROM {self.table_name}
                ORDER BY priority {order}, created_at ASC
                LIMIT 1
                FOR UPDATE SKIP LOCKED;
            """)
            row = cur.fetchone()
            if not row:
                self.conn.rollback()
                raise PriorityQueueEmptyError("Cannot extract from an empty priority queue.")

            item_id, priority, payload_raw, created_at = row
            
            cur.execute(f"DELETE FROM {self.table_name} WHERE item_id = %s;", (item_id,))
            self.conn.commit()

            payload = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
            return PriorityQueueItem(
                item_id=item_id,
                priority=float(priority),
                payload=payload,
                created_at=str(created_at) if created_at else None
            )

    def peek(self, mode: str = "min") -> PriorityQueueItem:
        """Views the top priority item (min or max) without removing it."""
        order = "ASC" if mode.lower() == "min" else "DESC"
        with self.conn.cursor() as cur:
            cur.execute(f"""
                SELECT item_id, priority, payload, created_at 
                FROM {self.table_name}
                ORDER BY priority {order}, created_at ASC
                LIMIT 1;
            """)
            row = cur.fetchone()
            if not row:
                raise PriorityQueueEmptyError("Cannot peek into an empty priority queue.")

            item_id, priority, payload_raw, created_at = row
            payload = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
            return PriorityQueueItem(
                item_id=item_id,
                priority=float(priority),
                payload=payload,
                created_at=str(created_at) if created_at else None
            )

    def update(self, item_id: str, new_priority: float) -> bool:
        """Updates the priority of an existing item by ID."""
        with self.conn.cursor() as cur:
            cur.execute(f"""
                UPDATE {self.table_name}
                SET priority = %s
                WHERE item_id = %s;
            """, (float(new_priority), str(item_id)))
            updated_count = cur.rowcount
        self.conn.commit()
        if updated_count == 0:
            raise ItemNotFoundError(f"Item '{item_id}' not found in priority queue.")
        return True

    def delete(self, item_id: str) -> bool:
        """Removes an item from the queue by ID."""
        with self.conn.cursor() as cur:
            cur.execute(f"DELETE FROM {self.table_name} WHERE item_id = %s;", (str(item_id),))
            deleted_count = cur.rowcount
        self.conn.commit()
        return deleted_count > 0

    def is_empty(self) -> bool:
        """Returns True if the priority queue contains 0 elements."""
        with self.conn.cursor() as cur:
            cur.execute(f"SELECT 1 FROM {self.table_name} LIMIT 1;")
            row = cur.fetchone()
        return row is None

    def size(self) -> int:
        """Returns total number of items in the queue."""
        with self.conn.cursor() as cur:
            cur.execute(f"SELECT COUNT(*) FROM {self.table_name};")
            count = cur.fetchone()[0]
        return count

    def get(self, item_id: str) -> Optional[PriorityQueueItem]:
        """Fetches item details without modifying queue."""
        with self.conn.cursor() as cur:
            cur.execute(f"""
                SELECT item_id, priority, payload, created_at 
                FROM {self.table_name}
                WHERE item_id = %s;
            """, (str(item_id),))
            row = cur.fetchone()
            if not row:
                return None
            item_id, priority, payload_raw, created_at = row
            payload = json.loads(payload_raw) if isinstance(payload_raw, str) else payload_raw
            return PriorityQueueItem(
                item_id=item_id,
                priority=float(priority),
                payload=payload,
                created_at=str(created_at) if created_at else None
            )

    def clear(self) -> int:
        """Clears all elements from the queue."""
        with self.conn.cursor() as cur:
            cur.execute(f"DELETE FROM {self.table_name};")
            cleared = cur.rowcount
        self.conn.commit()
        return cleared

    def close(self):
        """Closes PostgreSQL database connection."""
        if self.conn and not self._external_conn:
            self.conn.close()


class SQLiteStorage(StorageBackend):
    """
    File-based persistent Priority Queue Storage Engine using SQLite.
    Provides zero-configuration file persistence out of the box.
    """

    def __init__(self, db_path: str = "priority_queue.db", table_name: str = "priority_queue"):
        self.db_path = db_path
        self.table_name = table_name
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self):
        with self.conn as cur:
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {self.table_name} (
                    item_id TEXT PRIMARY KEY,
                    priority REAL NOT NULL,
                    payload TEXT,
                    created_at TEXT DEFAULT (STRFTIME('%Y-%m-%d %H:%M:%f', 'NOW'))
                );
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_min_priority 
                ON {self.table_name} (priority ASC, created_at ASC);
            """)
            cur.execute(f"""
                CREATE INDEX IF NOT EXISTS idx_{self.table_name}_max_priority 
                ON {self.table_name} (priority DESC, created_at ASC);
            """)

    def insert(self, item_id: str, priority: float, payload: Any = None) -> PriorityQueueItem:
        created_at_str = datetime.now(timezone.utc).isoformat()
        payload_json = json.dumps(payload) if payload is not None else None

        with self.conn:
            self.conn.execute(f"""
                INSERT INTO {self.table_name} (item_id, priority, payload, created_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(item_id) DO UPDATE SET
                    priority = excluded.priority,
                    payload = excluded.payload;
            """, (str(item_id), float(priority), payload_json, created_at_str))

        return PriorityQueueItem(
            item_id=str(item_id),
            priority=float(priority),
            payload=payload,
            created_at=created_at_str
        )

    def extract_min(self) -> PriorityQueueItem:
        return self._extract_by_order("ASC")

    def extract_max(self) -> PriorityQueueItem:
        return self._extract_by_order("DESC")

    def _extract_by_order(self, order: str) -> PriorityQueueItem:
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(f"""
                SELECT item_id, priority, payload, created_at 
                FROM {self.table_name}
                ORDER BY priority {order}, created_at ASC
                LIMIT 1;
            """)
            row = cur.fetchone()
            if not row:
                raise PriorityQueueEmptyError("Cannot extract from an empty priority queue.")

            item_id, priority, payload_raw, created_at = row["item_id"], row["priority"], row["payload"], row["created_at"]
            cur.execute(f"DELETE FROM {self.table_name} WHERE item_id = ?;", (item_id,))

        payload = json.loads(payload_raw) if payload_raw else None
        return PriorityQueueItem(
            item_id=item_id,
            priority=float(priority),
            payload=payload,
            created_at=created_at
        )

    def peek(self, mode: str = "min") -> PriorityQueueItem:
        order = "ASC" if mode.lower() == "min" else "DESC"
        cur = self.conn.cursor()
        cur.execute(f"""
            SELECT item_id, priority, payload, created_at 
            FROM {self.table_name}
            ORDER BY priority {order}, created_at ASC
            LIMIT 1;
        """)
        row = cur.fetchone()
        if not row:
            raise PriorityQueueEmptyError("Cannot peek into an empty priority queue.")

        payload = json.loads(row["payload"]) if row["payload"] else None
        return PriorityQueueItem(
            item_id=row["item_id"],
            priority=float(row["priority"]),
            payload=payload,
            created_at=row["created_at"]
        )

    def update(self, item_id: str, new_priority: float) -> bool:
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(f"""
                UPDATE {self.table_name}
                SET priority = ?
                WHERE item_id = ?;
            """, (float(new_priority), str(item_id)))
            if cur.rowcount == 0:
                raise ItemNotFoundError(f"Item '{item_id}' not found in priority queue.")
        return True

    def delete(self, item_id: str) -> bool:
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(f"DELETE FROM {self.table_name} WHERE item_id = ?;", (str(item_id),))
            return cur.rowcount > 0

    def is_empty(self) -> bool:
        cur = self.conn.cursor()
        cur.execute(f"SELECT 1 FROM {self.table_name} LIMIT 1;")
        return cur.fetchone() is None

    def size(self) -> int:
        cur = self.conn.cursor()
        cur.execute(f"SELECT COUNT(*) FROM {self.table_name};")
        return cur.fetchone()[0]

    def get(self, item_id: str) -> Optional[PriorityQueueItem]:
        cur = self.conn.cursor()
        cur.execute(f"""
            SELECT item_id, priority, payload, created_at 
            FROM {self.table_name}
            WHERE item_id = ?;
        """, (str(item_id),))
        row = cur.fetchone()
        if not row:
            return None
        payload = json.loads(row["payload"]) if row["payload"] else None
        return PriorityQueueItem(
            item_id=row["item_id"],
            priority=float(row["priority"]),
            payload=payload,
            created_at=row["created_at"]
        )

    def clear(self) -> int:
        with self.conn:
            cur = self.conn.cursor()
            cur.execute(f"DELETE FROM {self.table_name};")
            return cur.rowcount

    def close(self):
        if self.conn:
            self.conn.close()


class PersistentPriorityQueue:
    """
    Main Persistent Priority Queue Class.
    
    Supports PostgreSQL database and SQLite file-backed storage engines.
    Exposes core priority queue operations:
    - insert(item_id, priority, payload)
    - extract_min()
    - extract_max()
    - peek(mode='min') / peek_min() / peek_max()
    - update(item_id, new_priority)
    - delete(item_id)
    - is_empty()
    """

    def __init__(
        self,
        backend: str = "auto",
        db_path: str = "priority_queue.db",
        table_name: str = "priority_queue",
        pg_params: Optional[Dict[str, Any]] = None
    ):
        """
        Initializes the persistent priority queue.
        
        :param backend: 'postgres', 'sqlite', or 'auto'
        :param db_path: SQLite DB file path (used if backend is 'sqlite' or fallback)
        :param table_name: Database table name
        :param pg_params: Dict of PostgreSQL parameters (dbname, user, password, host, port, dsn)
        """
        self.table_name = table_name
        self.backend_type = backend.lower()

        if self.backend_type == "postgres":
            pg_kwargs = pg_params or {}
            self._storage = PostgreSQLStorage(table_name=table_name, **pg_kwargs)
        elif self.backend_type == "sqlite":
            self._storage = SQLiteStorage(db_path=db_path, table_name=table_name)
        elif self.backend_type == "auto":
            # Try PostgreSQL if parameters/env provided and psycopg available, else fallback to SQLite
            if HAS_POSTGRES and (pg_params or os.environ.get("DATABASE_URL") or os.environ.get("PGHOST")):
                try:
                    pg_kwargs = pg_params or {}
                    self._storage = PostgreSQLStorage(table_name=table_name, **pg_kwargs)
                    self.backend_type = "postgres"
                except Exception as e:
                    print(f"[PersistentPriorityQueue] PostgreSQL connection failed ({e}), falling back to SQLite.")
                    self._storage = SQLiteStorage(db_path=db_path, table_name=table_name)
                    self.backend_type = "sqlite"
            else:
                self._storage = SQLiteStorage(db_path=db_path, table_name=table_name)
                self.backend_type = "sqlite"
        else:
            raise ValueError(f"Unsupported backend: '{backend}'. Supported: 'postgres', 'sqlite', 'auto'.")

    def insert(self, item_id: str, priority: float, payload: Any = None) -> PriorityQueueItem:
        """
        Inserts an item into the priority queue with a priority key.
        If item_id already exists, updates its priority and payload.
        """
        return self._storage.insert(item_id=str(item_id), priority=float(priority), payload=payload)

    def extract_min(self) -> PriorityQueueItem:
        """Removes and returns the item with the smallest priority key."""
        return self._storage.extract_min()

    def extract_max(self) -> PriorityQueueItem:
        """Removes and returns the item with the largest priority key."""
        return self._storage.extract_max()

    def peek(self, mode: str = "min") -> PriorityQueueItem:
        """Inspects the top priority item (mode='min' or mode='max') without removing it."""
        return self._storage.peek(mode=mode)

    def peek_min(self) -> PriorityQueueItem:
        """Inspects the minimum priority item without removing it."""
        return self._storage.peek(mode="min")

    def peek_max(self) -> PriorityQueueItem:
        """Inspects the maximum priority item without removing it."""
        return self._storage.peek(mode="max")

    def update(self, item_id: str, new_priority: float) -> bool:
        """Updates the priority value of an existing item."""
        return self._storage.update(item_id=str(item_id), new_priority=float(new_priority))

    def delete(self, item_id: str) -> bool:
        """Deletes an item from the priority queue by item_id."""
        return self._storage.delete(item_id=str(item_id))

    def is_empty(self) -> bool:
        """Returns True if queue is empty, False otherwise."""
        return self._storage.is_empty()

    def size(self) -> int:
        """Returns current count of items in the queue."""
        return self._storage.size()

    def get(self, item_id: str) -> Optional[PriorityQueueItem]:
        """Retrieves item without extraction."""
        return self._storage.get(item_id=str(item_id))

    def clear(self) -> int:
        """Empties the priority queue."""
        return self._storage.clear()

    def close(self):
        """Closes storage connection."""
        self._storage.close()

    def __len__(self) -> int:
        return self.size()

    def __bool__(self) -> bool:
        return not self.is_empty()

    def __repr__(self) -> str:
        return f"<PersistentPriorityQueue backend='{self.backend_type}' size={self.size()}>"


# Convenient functional wrapper aliases matching exact signature demands
def create_queue(backend: str = "auto", **kwargs) -> PersistentPriorityQueue:
    return PersistentPriorityQueue(backend=backend, **kwargs)


if __name__ == "__main__":
    print("Persistent Priority Queue module successfully loaded.")
    pq = PersistentPriorityQueue(backend="sqlite", db_path=":memory:")
    pq.insert("task-101", priority=3.5, payload={"task": "Process Invoice"})
    pq.insert("task-102", priority=1.0, payload={"task": "Security Patch"})
    pq.insert("task-103", priority=5.0, payload={"task": "Generate Report"})

    print(f"Queue Size: {len(pq)}")
    print(f"Peek Min: {pq.peek_min()}")
    print(f"Extract Min: {pq.extract_min()}")
    print(f"Extract Max: {pq.extract_max()}")
    print(f"Is Empty: {pq.is_empty()}")
