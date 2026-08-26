"""
Example 6: Distributed Background Job Queue with Crash Persistence
Description: Worker task processing with crash recovery where state survives application restarts.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

def main():
    print("=" * 70)
    print(" EXAMPLE 6: Distributed Background Job Queue with Crash Persistence")
    print("=" * 70)

    db_path = "background_jobs_persisted.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    print("\n--- PHASE 1: Producer Enqueues Jobs & Process Crashes ---")
    pq_producer = PersistentPriorityQueue(backend="sqlite", db_path=db_path)

    jobs = [
        ("JOB-A1", 3.0, {"action": "Send Welcome Email", "email": "user@example.com"}),
        ("JOB-B2", 1.0, {"action": "Charge Credit Card", "amount": "$99.00"}),
        ("JOB-C3", 5.0, {"action": "Generate PDF Receipt", "invoice_id": "INV-77"}),
        ("JOB-D4", 2.0, {"action": "Process Webhook Event", "source": "Stripe"}),
    ]

    for job_id, priority, payload in jobs:
        pq_producer.insert(item_id=job_id, priority=priority, payload=payload)
        print(f"   [Enqueued] {job_id} | Priority: {priority} | {payload['action']}")

    print(f"\n   Active Queue Size Before Crash: {len(pq_producer)} jobs")
    print("   [CRASH SIMULATION] Closing database connection unexpectedly...")
    pq_producer.close()
    del pq_producer

    print("\n--- PHASE 2: Consumer Worker Recovers Queue State From Storage ---")
    pq_worker = PersistentPriorityQueue(backend="sqlite", db_path=db_path)
    print(f"   [RECOVERY SUCCESSFUL] Recovered Queue Size: {len(pq_worker)} jobs!")

    print("\n--- PHASE 3: Processing Recovered Jobs in Priority Order ---")
    job_count = 1
    while not pq_worker.is_empty():
        job = pq_worker.extract_min()
        print(f"   [Worker Executing #{job_count}] Job {job.item_id} (Priority {job.priority}) => {job.payload['action']}")
        job_count += 1

    pq_worker.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    print("\nBackground Job Queue Example Executed Successfully!")

if __name__ == "__main__":
    main()
