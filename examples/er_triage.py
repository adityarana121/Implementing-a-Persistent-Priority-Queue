"""
Example 4: Healthcare Emergency Room (ER) Patient Triage
Description: Medical triage management using PersistentPriorityQueue to prioritize patients by acuity.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

def main():
    print("=" * 70)
    print(" EXAMPLE 4: Healthcare Emergency Room (ER) Patient Triage")
    print("=" * 70)

    db_path = "er_triage_demo.db"
    if os.path.exists(db_path):
        os.remove(db_path)

    pq = PersistentPriorityQueue(backend="sqlite", db_path=db_path)

    print("\n1. Admitting patients to ER Triage Queue...")
    patients = [
        ("PATIENT-001", 4.0, {"name": "John Doe", "condition": "Minor Sprain"}),
        ("PATIENT-002", 2.0, {"name": "Jane Smith", "condition": "High Fever & Dehydration"}),
        ("PATIENT-003", 1.0, {"name": "Robert Brown", "condition": "Chest Pain / Suspected Cardiac Event"}),
        ("PATIENT-004", 3.0, {"name": "Alice Johnson", "condition": "Deep Cut on Hand"}),
    ]

    for p_id, triage_level, payload in patients:
        pq.insert(item_id=p_id, priority=triage_level, payload=payload)
        print(f"   [Admitted] {p_id} | Triage Level {triage_level} | Patient: {payload['name']}")

    print(f"\n   Total Waiting Patients: {len(pq)}")

    print("\n2. Patient Status Update (John Doe condition worsens: Triage 4.0 -> 1.0 Emergency)...")
    pq.update("PATIENT-001", new_priority=1.0)
    updated_info = pq.get("PATIENT-001")
    print(f"   Updated {updated_info.item_id}: New Triage Level = {updated_info.priority}")

    print("\n3. Calling Patients into Trauma Rooms for Treatment (Min-Triage Extraction)...")
    room = 1
    while not pq.is_empty():
        patient = pq.extract_min()
        print(f"   [Trauma Room {room}] Treating {patient.item_id:<12} | Triage Level {patient.priority} | {patient.payload['name']}: {patient.payload['condition']}")
        room += 1

    pq.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    print("\nER Patient Triage Example Executed Successfully!")

if __name__ == "__main__":
    main()
