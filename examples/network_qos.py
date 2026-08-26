"""
Example 5: Network Packet Quality of Service (QoS) Scheduler
Description: Packet prioritization using PersistentPriorityQueue (Max-Extraction) for latency-sensitive traffic.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

def main():
    print("=" * 70)
    print(" EXAMPLE 5: Network Packet Quality of Service (QoS) Scheduler")
    print("=" * 70)

    db_path = "qos_demo.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    pq = PersistentPriorityQueue(backend="sqlite", db_path=db_path)

    print("\n1. Enqueuing Network Packets into Router Ingress Queue...")
    packets = [
        ("PKT-001", 10.0, {"type": "FTP File Transfer", "size_kb": 1400, "dest": "192.168.1.50"}),
        ("PKT-002", 90.0, {"type": "VoIP Voice Call", "size_kb": 64, "dest": "192.168.1.10"}),
        ("PKT-003", 50.0, {"type": "HTTP Web Video", "size_kb": 512, "dest": "192.168.1.22"}),
        ("PKT-004", 100.0, {"type": "BGP Network Control", "size_kb": 32, "dest": "192.168.1.1"}),
        ("PKT-005", 20.0, {"type": "Email Sync (IMAP)", "size_kb": 256, "dest": "192.168.1.75"}),
    ]

    for pkt_id, priority, payload in packets:
        pq.insert(item_id=pkt_id, priority=priority, payload=payload)
        print(f"   [Ingress] {pkt_id} | Priority Score: {priority:<5} | Packet Type: {payload['type']}")

    print(f"\n   Total Packets in Ingress Queue: {len(pq)}")

    print("\n2. Transmitting Packets over Egress Link (Max-Priority Extraction)...")
    slot = 1
    while not pq.is_empty():
        pkt = pq.extract_max()
        print(f"   [Egress Slot {slot}] Transmitting {pkt.item_id:<8} | Priority: {pkt.priority:<5} | {pkt.payload['type']} ({pkt.payload['size_kb']} KB)")
        slot += 1

    pq.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    print("\nNetwork QoS Scheduler Example Executed Successfully!")

if __name__ == "__main__":
    main()
