"""
Master Runner: examples/run_all.py
Description: Runs all 6 persistent priority queue real-world use case examples.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import task_scheduler
import dijkstra
import huffman
import er_triage
import network_qos
import background_jobs

def main():
    print("\n" + "#" * 80)
    print("   PERSISTENT PRIORITY QUEUE - REAL-WORLD EXAMPLES SUITE")
    print("#" * 80 + "\n")

    task_scheduler.main()
    print("\n")

    dijkstra.main()
    print("\n")

    huffman.main()
    print("\n")

    er_triage.main()
    print("\n")

    network_qos.main()
    print("\n")

    background_jobs.main()
    print("\n")

    print("#" * 80)
    print("   ALL 6 REAL-WORLD EXAMPLES EXECUTED SUCCESSFULLY!")
    print("#" * 80)

if __name__ == "__main__":
    main()
