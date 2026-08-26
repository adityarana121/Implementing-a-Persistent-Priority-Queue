"""
Example 1: Operating System Task & CPU Scheduler
Description: Process scheduling using PersistentPriorityQueue where tasks are
             scheduled and executed according to CPU priority levels with preemption.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

def main():
    print("=" * 70)
    print(" EXAMPLE 1: Operating System Task & CPU Scheduler")
    print("=" * 70)

    db_path = "task_scheduler_demo.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    pq = PersistentPriorityQueue(backend="sqlite", db_path=db_path)

    print("\n1. Submitting processes with different CPU priorities...")
    processes = [
        ("PID-101", 5.0, {"name": "User Browser Window", "user": "alice"}),
        ("PID-102", 1.0, {"name": "Kernel Memory Manager", "user": "root"}),
        ("PID-103", 10.0, {"name": "Background Disk Indexer", "user": "system"}),
        ("PID-104", 2.0, {"name": "Real-time Audio Server", "user": "audio"}),
        ("PID-105", 5.0, {"name": "IDE Language Server", "user": "alice"}),
    ]

    for pid, priority, payload in processes:
        pq.insert(item_id=pid, priority=priority, payload=payload)
        print(f"   [Enqueued] {pid} | Priority: {priority:<4} | Process: {payload['name']}")

    print(f"\n   Total Process Queue Count: {len(pq)}")

    print("\n2. Simulating Preemption: Elevating 'IDE Language Server' priority (5.0 -> 0.5)...")
    pq.update("PID-105", new_priority=0.5)
    top_proc = pq.peek_min()
    print(f"   Highest Priority Process Now: {top_proc.item_id} ({top_proc.payload['name']}) with priority {top_proc.priority}")

    print("\n3. Executing processes on CPU (Min-Priority Extraction)...")
    cycle = 1
    while not pq.is_empty():
        proc = pq.extract_min()
        print(f"   [CPU Cycle {cycle}] Executing {proc.item_id:<8} | Priority: {proc.priority:<4} | {proc.payload['name']}")
        cycle += 1

    pq.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    print("\nOS Task Scheduler Example Executed Successfully!")

if __name__ == "__main__":
    main()
