# Persistent Priority Queue

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-3776AB.svg?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15+-4169E1.svg?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![SQLite](https://img.shields.io/badge/SQLite-3-003B57.svg?style=flat-square&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg?style=flat-square)](LICENSE)

A high-performance, process-safe priority queue library for Python backed by PostgreSQL and SQLite. Combines $O(\log N)$ priority queue operations with ACID database durability and lock-free concurrent extraction across distributed workers.

---

## Why Persistent Priority Queue?

In-memory priority queues (`heapq`, `queue.PriorityQueue`) lose all enqueued items if a process restarts or crashes. Conversely, traditional DB queues often suffer from polling overhead or lock contention.

This library uses B-Tree composite database indexing on `(priority, created_at)` to deliver:

- **Crash Resilience**: Enqueued items are persisted instantly with ACID guarantees.
- **Lock-Free Concurrency**: Multi-worker process consumption using PostgreSQL's `FOR UPDATE SKIP LOCKED` (zero lock contention or double-processing).
- **Deterministic FIFO Tie-Breaking**: Secondary timestamp sorting guarantees strict First-In-First-Out execution for identical priorities.
- **Dual Engine**: Dual PostgreSQL and SQLite support with zero-config auto-backend detection.
- **Dynamic In-Place Operations**: $O(\log N)$ priority mutations and key-based deletions.

---

## Quick Start

### Installation

```bash
pip install -r requirements.txt
```

### Basic Usage

```python
from module import PersistentPriorityQueue

# Auto-detects backend: uses PostgreSQL if available, otherwise SQLite file
pq = PersistentPriorityQueue(backend="auto", db_path="priority_queue.db")

# Enqueue items: insert(item_id, priority, payload)
pq.insert("job_101", priority=10.0, payload={"task": "Send Email Digest"})
pq.insert("job_102", priority=1.0, payload={"task": "Apply Security Patch"})
pq.insert("job_103", priority=5.0, payload={"task": "Generate Monthly Invoice"})

# Peek item with lowest priority numerical value (highest urgency)
print(pq.peek_min().item_id)  # -> 'job_102'

# Update priority of an existing item in-place
pq.update("job_103", new_priority=0.5)
print(pq.peek_min().item_id)  # -> 'job_103'

# Extract top priority item (atomically removes from database)
job = pq.extract_min()
print(f"Executing: {job.item_id} (Priority: {job.priority})")  # -> 'job_103'

# Extract max item (lowest urgency)
max_job = pq.extract_max()
print(f"Lowest priority item: {max_job.item_id}")  # -> 'job_101'
```

---

## Architecture & Database Indexing

Queries are optimized using composite B-Tree indexes on `(priority, created_at)`:

```
  Queue Table Schema
 ┌──────────┬──────────┬─────────────────────────────┬──────────────────┐
 │ item_id  │ priority │ created_at                  │ payload (JSONB)  │
 ├──────────┼──────────┼─────────────────────────────┼──────────────────┤
 │ job_103  │ 0.5      │ 2026-08-26 13:40:00.123456  │ {"task": ...}    │
 └──────────┴──────────┴─────────────────────────────┴──────────────────┘
                             │
                B-Tree Composite Indexes
     ┌───────────────────────┴───────────────────────┐
     ▼                                               ▼
idx_priority_min                                idx_priority_max
(priority ASC, created_at ASC)                  (priority DESC, created_at ASC)
 ──> O(log N) Min Extraction                     ──> O(log N) Max Extraction
```

### Concurrent Worker Safety

When running multiple consumer processes against PostgreSQL, `.extract_min()` executes inside a row-level transaction:

```sql
SELECT item_id, priority, payload, created_at
FROM priority_queue
ORDER BY priority ASC, created_at ASC
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

This guarantees that multiple worker threads or containers claim distinct tasks simultaneously without waiting on locks.

---

## API Reference

### `PersistentPriorityQueue` Methods

| Method | Parameters | Returns | Description |
| :--- | :--- | :--- | :--- |
| `insert()` | `item_id: str, priority: float, payload: Any = None` | `PriorityQueueItem` | Enqueues a new item or updates priority & payload if `item_id` exists. |
| `extract_min()` | None | `PriorityQueueItem` | Atomically pops and returns the lowest priority element. |
| `extract_max()` | None | `PriorityQueueItem` | Atomically pops and returns the highest priority element. |
| `peek_min()` | None | `PriorityQueueItem` | Returns the lowest priority element without removing it. |
| `peek_max()` | None | `PriorityQueueItem` | Returns the highest priority element without removing it. |
| `peek()` | `mode: str = "min"` | `PriorityQueueItem` | Alias for `peek_min()` (`mode="min"`) or `peek_max()` (`mode="max"`). |
| `update()` | `item_id: str, new_priority: float` | `bool` | Mutates priority of an existing element by `item_id`. |
| `delete()` | `item_id: str` | `bool` | Removes element matching `item_id` from the queue. |
| `get()` | `item_id: str` | `Optional[PriorityQueueItem]` | Retrieves item by `item_id` without popping. |
| `is_empty()` | None | `bool` | Checks if queue contains zero elements. |
| `size()` | None | `int` | Returns current total enqueued count (also supports `len(pq)`). |
| `clear()` | None | `int` | Empties queue and returns count of removed items. |

### Data Structures & Exceptions

- **`PriorityQueueItem`**: Immutable dataclass containing `item_id`, `priority`, `payload`, and `created_at`. Unpackable as `item_id, priority, payload = item`.
- **`PriorityQueueEmptyError`**: Raised on `extract_*` or `peek_*` operations when the queue is empty.
- **`ItemNotFoundError`**: Raised when attempting to `update` or `delete` an unknown `item_id`.

---

## Performance & Complexity Matrix

| Operation | In-Memory Binary Heap | Fibonacci Heap | Persistent Relational Index |
| :--- | :---: | :---: | :---: |
| **Insert** | $O(\log N)$ | $O(1)$ amortized | $O(\log N)$ |
| **Extract Min / Max** | $O(\log N)$ | $O(\log N)$ | $O(\log N)$ |
| **Peek Min / Max** | $O(1)$ | $O(1)$ | $O(1)$ indexed |
| **Update Priority** | $O(N)$ / $O(\log N)$* | $O(1)$ amortized | $O(\log N)$ indexed |
| **Delete Item** | $O(N)$ / $O(\log N)$* | $O(\log N)$ amortized | $O(\log N)$ indexed |
| **State Persistence** | ❌ Memory-only | ❌ Memory-only | ✅ Full ACID Durability |
| **Crash Resilience** | ❌ Data lost on crash | ❌ Data lost on crash | ✅ Instant State Recovery |
| **Process Concurrency** | ❌ Thread Lock Required | ❌ Thread Lock Required | ✅ Multi-Process `SKIP LOCKED` |

*\*Requires auxiliary lookup table in-memory.*

---

## Real-World Applications

Standalone runnable demonstrations for 6 real-world domain use cases are located in the [`examples/`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples) directory:

| Domain | Example Script | Primary Feature Used | Description |
| :--- | :--- | :--- | :--- |
| **Operating Systems** | [`examples/task_scheduler.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/task_scheduler.py) | `update()`, `extract_min()` | Preemptive CPU process scheduler handling dynamic priority elevation. |
| **Graph Algorithms** | [`examples/dijkstra.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/dijkstra.py) | `update()`, `extract_min()` | Dijkstra's shortest path routing algorithm with persistent tentative node distances. |
| **Data Compression** | [`examples/huffman.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/huffman.py) | `extract_min()`, `insert()` | Builds optimal variable-length prefix codes by merging minimum-frequency tree nodes. |
| **Healthcare Logistics** | [`examples/er_triage.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/er_triage.py) | FIFO Tie-breaking | Emergency room patient admission ordering by acuity score with strict arrival timestamping. |
| **Network Traffic** | [`examples/network_qos.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/network_qos.py) | `extract_max()` | Quality of Service packet scheduler prioritizing VoIP and control packets over bulk transfers. |
| **Distributed Systems** | [`examples/background_jobs.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/examples/background_jobs.py) | Crash recovery | Simulates process failure mid-execution and verifies 100% queue recovery from storage. |

Execute the full suite of real-world examples:

```bash
python examples/run_all.py
```

---

## Running with Docker

Run PostgreSQL 15 and the test runner in Docker:

```bash
docker compose up --build
```

---

## Running Unit Tests

Run the test suite covering backend initialization, concurrency, operations, and persistence:

```bash
python test_module.py
```

---

## Project Structure

```
.
├── module.py            # Main library implementation (PostgreSQL & SQLite backends)
├── test_module.py       # Unit and integration test suite
├── init_db.sql          # PostgreSQL DDL schema & composite index definitions
├── docker-compose.yml   # PostgreSQL + App Docker setup
├── Dockerfile           # App container configuration
├── requirements.txt     # Dependency definitions
└── examples/            # Runnable real-world use case demonstrations
    ├── task_scheduler.py
    ├── dijkstra.py
    ├── huffman.py
    ├── er_triage.py
    ├── network_qos.py
    ├── background_jobs.py
    └── run_all.py
```

---

## Submission Details

- **Assignment**: Persistent Priority Queue Implementation
- **Language**: Python 3.8+ ([`module.py`](file:///c:/Users/adity/Desktop/SDE%20Intern/module.py))
- **Storage Backends**: PostgreSQL (Production) & SQLite (Standalone Zero-Config)

