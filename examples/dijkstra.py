"""
Example 2: Dijkstra's Shortest Path Algorithm
Description: Graph routing and shortest path calculation using PersistentPriorityQueue.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

def dijkstra_shortest_path(graph, start_node, target_node, db_path="dijkstra_demo.db"):
    if os.path.exists(db_path):
        os.remove(db_path)

    pq = PersistentPriorityQueue(backend="sqlite", db_path=db_path)
    distances = {node: float('inf') for node in graph}
    previous = {node: None for node in graph}

    distances[start_node] = 0.0
    for node, dist in distances.items():
        pq.insert(item_id=node, priority=dist, payload={"node": node})

    print(f"   Starting Dijkstra Search from '{start_node}' to '{target_node}'...")

    while not pq.is_empty():
        current_node_id, current_dist, _ = pq.extract_min()

        if current_dist == float('inf'):
            break

        if current_node_id == target_node:
            break

        for neighbor, weight in graph[current_node_id].items():
            alt_distance = current_dist + weight
            if alt_distance < distances[neighbor]:
                distances[neighbor] = alt_distance
                previous[neighbor] = current_node_id
                pq.update(item_id=neighbor, new_priority=alt_distance)

    pq.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    path = []
    curr = target_node
    while curr is not None:
        path.append(curr)
        curr = previous[curr]
    path.reverse()

    return distances[target_node], path


def main():
    print("=" * 70)
    print(" EXAMPLE 2: Dijkstra's Shortest Path Algorithm")
    print("=" * 70)

    city_graph = {
        "New York": {"Chicago": 1200, "Atlanta": 1400, "Boston": 350},
        "Boston": {"New York": 350, "Chicago": 1500},
        "Chicago": {"New York": 1200, "Boston": 1500, "Denver": 1600, "Atlanta": 1100},
        "Atlanta": {"New York": 1400, "Chicago": 1100, "Dallas": 1250, "Miami": 1000},
        "Miami": {"Atlanta": 1000, "Dallas": 2000},
        "Dallas": {"Atlanta": 1250, "Chicago": 1400, "Denver": 1200, "Los Angeles": 2200},
        "Denver": {"Chicago": 1600, "Dallas": 1200, "Los Angeles": 1600, "Seattle": 2100},
        "Seattle": {"Denver": 2100, "Los Angeles": 1800},
        "Los Angeles": {"Dallas": 2200, "Denver": 1600, "Seattle": 1800}
    }

    shortest_dist, path = dijkstra_shortest_path(city_graph, start_node="Boston", target_node="Los Angeles")

    print(f"\n   Calculated Shortest Path: {' -> '.join(path)}")
    print(f"   Total Highway Distance: {shortest_dist} km")

    print("\nDijkstra's Algorithm Example Executed Successfully!")

if __name__ == "__main__":
    main()
