#!/usr/bin/env python3
"""
Cache Cleanup Script

This script cleans up the cache_index.csv file by removing duplicate entries
based on hash values. When duplicates are found, it keeps the entry with the
best model according to the priority ranking and removes all others.

Model Priority (best to worst):
1. gemini-3-flash-preview
2. gemini-2.5-flash
3. gemini-2.5-flash-lite
4. Other models (lower priority)

Usage:
    python cleanup_cache.py
"""

import csv
from collections import defaultdict
from pathlib import Path


# Model priority ranking (lower number = higher priority)
MODEL_PRIORITY = {
    'gemini-3-flash-preview': 1,
    'gemini-2.5-flash': 2,
    'gemini-2.5-flash-lite': 3,
    'gemini-2.0-flash-001': 4,
    'gemini-2.0-flash-lite': 5,
}

# Default priority for unknown models
DEFAULT_PRIORITY = 999


def get_model_priority(model_name: str) -> int:
    """
    Get the priority ranking for a model.

    Args:
        model_name: Name of the model

    Returns:
        Priority ranking (lower is better)
    """
    return MODEL_PRIORITY.get(model_name, DEFAULT_PRIORITY)


def read_cache_index(csv_path: Path) -> tuple:
    """
    Read the cache index CSV file.

    Args:
        csv_path: Path to cache_index.csv

    Returns:
        Tuple of (header, rows_list)
    """
    with open(csv_path, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        header = reader.fieldnames
        rows = list(reader)
    return header, rows


def find_duplicates(rows: list) -> dict:
    """
    Find duplicate entries based on hash values.

    Args:
        rows: List of row dictionaries

    Returns:
        Dictionary mapping hash to list of row dictionaries
    """
    hash_groups = defaultdict(list)

    for row in rows:
        hash_value = row['hash']
        hash_groups[hash_value].append(row)

    # Filter to only duplicates (more than 1 entry per hash)
    duplicates = {h: rows for h, rows in hash_groups.items() if len(rows) > 1}

    return duplicates


def select_best_row(rows: list) -> tuple:
    """
    Select the best row from a group of duplicates based on model priority.

    Args:
        rows: List of row dictionaries with the same hash

    Returns:
        Tuple of (best_row, removed_rows)
    """
    # Sort by model priority (lower priority number = better)
    sorted_rows = sorted(rows, key=lambda r: get_model_priority(r['model_used']))

    best_row = sorted_rows[0]
    removed_rows = sorted_rows[1:]

    return best_row, removed_rows


def write_cache_index(csv_path: Path, header: list, rows: list):
    """
    Write the cleaned cache index CSV file.

    Args:
        csv_path: Path to cache_index.csv
        header: CSV header
        rows: List of row dictionaries to write
    """
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def main():
    """Main cleanup function."""
    script_dir = Path(__file__).parent
    csv_path = script_dir / "cache_index.csv"

    if not csv_path.exists():
        print(f"[ERROR] Cache index not found: {csv_path}")
        return

    print("="*80)
    print("CACHE CLEANUP - DUPLICATE REMOVAL")
    print("="*80)
    print(f"Target file: {csv_path}")
    print()

    # Read the CSV
    print("[1/5] Reading cache_index.csv...")
    header, rows = read_cache_index(csv_path)
    print(f"      Total entries: {len(rows)}")
    print()

    # Find duplicates
    print("[2/5] Finding duplicates...")
    duplicates = find_duplicates(rows)
    print(f"      Duplicate hash groups found: {len(duplicates)}")
    print(f"      Unique hashes: {len(rows) - sum(len(group) - 1 for group in duplicates.values())}")
    print()

    if not duplicates:
        print("[INFO] No duplicates found! Cache is already clean.")
        print("="*80)
        return

    # Process duplicates
    print("[3/5] Processing duplicate groups...")
    print()

    rows_to_keep = []
    rows_to_remove = []

    # First, collect all rows that are NOT duplicates
    all_duplicate_hashes = set(duplicates.keys())
    for row in rows:
        if row['hash'] not in all_duplicate_hashes:
            rows_to_keep.append(row)

    # Process each duplicate group
    for group_num, (hash_value, duplicate_rows) in enumerate(duplicates.items(), 1):
        print(f"{'─'*80}")
        print(f"Duplicate Group #{group_num} - Hash: {hash_value[:16]}...")
        print(f"{'─'*80}")
        print(f"Total duplicates: {len(duplicate_rows)}")
        print()

        # Show all rows in this group
        print("All entries with this hash:")
        for i, row in enumerate(duplicate_rows, 1):
            priority = get_model_priority(row['model_used'])
            print(f"  [{i}] Model: {row['model_used']:<30} Priority: {priority:>3}  "
                  f"Timestamp: {row['timestamp']}  Items: {row['item_count']}")
        print()

        # Select best row
        best_row, removed = select_best_row(duplicate_rows)

        # Show decision
        print(f"✓ KEEPING:  Model: {best_row['model_used']:<30} Priority: {get_model_priority(best_row['model_used']):>3}")
        print(f"            Timestamp: {best_row['timestamp']}, Items: {best_row['item_count']}")
        print(f"            Filename: {best_row['filename']}")
        print()

        print(f"✗ REMOVING: {len(removed)} duplicate(s)")
        for i, row in enumerate(removed, 1):
            print(f"    [{i}] Model: {row['model_used']:<30} Priority: {get_model_priority(row['model_used']):>3}")
            print(f"        Timestamp: {row['timestamp']}, Items: {row['item_count']}")
            print(f"        Filename: {row['filename']}")
        print()

        # Add to lists
        rows_to_keep.append(best_row)
        rows_to_remove.extend(removed)

    # Summary
    print("="*80)
    print("[4/5] Cleanup Summary")
    print("="*80)
    print(f"Original entries:        {len(rows)}")
    print(f"Duplicate groups found:  {len(duplicates)}")
    print(f"Entries to keep:         {len(rows_to_keep)}")
    print(f"Entries to remove:       {len(rows_to_remove)}")
    print(f"Final entries:           {len(rows_to_keep)}")
    print()

    # Model breakdown of removed entries
    removed_by_model = defaultdict(int)
    for row in rows_to_remove:
        removed_by_model[row['model_used']] += 1

    if removed_by_model:
        print("Removed entries by model:")
        for model, count in sorted(removed_by_model.items(), key=lambda x: get_model_priority(x[0])):
            print(f"  - {model}: {count} entries")
        print()

    # Write cleaned CSV
    print("[5/5] Writing cleaned cache_index.csv...")
    write_cache_index(csv_path, header, rows_to_keep)
    print("      ✓ File updated successfully!")
    print()

    print("="*80)
    print("CLEANUP COMPLETE!")
    print("="*80)
    print(f"Removed {len(rows_to_remove)} duplicate entries")
    print(f"Kept {len(rows_to_keep)} unique entries (with best models)")
    print("="*80)


if __name__ == "__main__":
    main()

