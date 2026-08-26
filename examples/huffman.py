"""
Example 3: Huffman Coding Data Compression
Description: Prefix code generation using PersistentPriorityQueue to merge lowest frequency nodes.
"""

import sys
import os
import uuid
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from module import PersistentPriorityQueue

class HuffmanNode:
    def __init__(self, char, freq, left=None, right=None):
        self.char = char
        self.freq = freq
        self.left = left
        self.right = right

    def is_leaf(self):
        return self.left is None and self.right is None


def build_huffman_tree(text, db_path="huffman_demo.db"):
    if os.path.exists(db_path):
        os.remove(db_path)

    freq_map = {}
    for ch in text:
        freq_map[ch] = freq_map.get(ch, 0) + 1

    pq = PersistentPriorityQueue(backend="sqlite", db_path=db_path)
    nodes_store = {}

    print("\n1. Enqueuing character frequencies into Priority Queue...")
    for char, freq in freq_map.items():
        node_id = f"node-{uuid.uuid4().hex[:6]}"
        h_node = HuffmanNode(char, freq)
        nodes_store[node_id] = h_node
        pq.insert(item_id=node_id, priority=float(freq), payload={"char": char, "freq": freq})

    print("\n2. Merging lowest-frequency tree nodes using Min-Extractions...")
    merge_step = 1
    while len(pq) > 1:
        id1, freq1, _ = pq.extract_min()
        id2, freq2, _ = pq.extract_min()

        node1 = nodes_store[id1]
        node2 = nodes_store[id2]

        merged_node = HuffmanNode(char=None, freq=freq1 + freq2, left=node1, right=node2)
        merged_id = f"parent-{merge_step}-{uuid.uuid4().hex[:4]}"
        nodes_store[merged_id] = merged_node

        pq.insert(item_id=merged_id, priority=merged_node.freq, payload={"char": "MERGED", "freq": merged_node.freq})
        merge_step += 1

    root_id, _, _ = pq.extract_min()
    root_node = nodes_store[root_id]

    pq.close()
    if os.path.exists(db_path):
        os.remove(db_path)

    return root_node


def generate_codes(node, prefix="", code_map=None):
    if code_map is None:
        code_map = {}
    if node is None:
        return code_map

    if node.is_leaf():
        code_map[node.char] = prefix
    else:
        generate_codes(node.left, prefix + "0", code_map)
        generate_codes(node.right, prefix + "1", code_map)

    return code_map


def main():
    print("=" * 70)
    print(" EXAMPLE 3: Huffman Coding Data Compression Tree")
    print("=" * 70)

    sample_text = "SARALWEB SDE INTERVIEW ASSIGNMENT PRIORITY QUEUE"
    print(f"\nSample Input Text: \"{sample_text}\"")

    root = build_huffman_tree(sample_text)
    codes = generate_codes(root)

    print("\n3. Generated Optimal Prefix Codes (Huffman Table):")
    print("-" * 40)
    print(f" {'Character':<12} | {'Huffman Binary Code':<20}")
    print("-" * 40)
    for char, code in sorted(codes.items()):
        display_char = f"'{char}'" if char != ' ' else "'SPACE'"
        print(f" {display_char:<12} | {code:<20}")
    print("-" * 40)

    print("\nHuffman Coding Example Executed Successfully!")

if __name__ == "__main__":
    main()
