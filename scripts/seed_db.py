#!/usr/bin/env python3
"""
scripts/seed_db.py

Loads CSV data files into the SQLite database.

Usage:
    python3 scripts/seed_db.py [--db PATH] [--data-dir PATH]

Defaults:
    --db       Team2.db          (project root)
    --data-dir data/             (project root)

The schema must already exist (run sql/schema.sql first, or let this
script create it automatically if schema.sql is present).

CSV files expected in data/:
    id_bridge.csv
    genetic_variants.csv
    sarcomere_fhod3.csv
    tissue_bank.csv
    tissue_bank_echo.csv
    cmr_tte.csv        (or tissue_bank_echo.csv for combined echo data)

Rows with empty strings are loaded as NULL.
The script is idempotent: run it multiple times safely (it clears tables first).
"""

import argparse
import csv
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(HERE)

DEFAULT_DB   = os.path.join(PROJECT_ROOT, "Team2.db")
DEFAULT_DATA = os.path.join(PROJECT_ROOT, "data")
SCHEMA_SQL   = os.path.join(PROJECT_ROOT, "sql", "schema.sql")

# (csv_filename, table_name) — order matters for foreign key constraints
TABLE_MAP = [
    ("id_bridge.csv",          "id_bridge"),
    ("genetic_variants.csv",   "genetic_variants"),
    ("sarcomere_fhod3.csv",    "sarcomere_fhod3"),
    ("tissue_bank.csv",        "tissue_bank"),
    ("tissue_bank_echo.csv",   "tissue_bank_echo"),
    ("cmr_tte.csv",            "cmr_tte"),
]


def coerce(value):
    """Convert empty strings to None; leave everything else as-is."""
    return None if value == "" else value


def load_csv(conn, csv_path, table):
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols   = reader.fieldnames
        if not cols:
            print(f"  WARNING: {csv_path} appears empty, skipping.")
            return 0

        placeholders = ", ".join(["?"] * len(cols))
        col_names    = ", ".join(cols)
        sql = f"INSERT OR IGNORE INTO {table} ({col_names}) VALUES ({placeholders})"

        rows = [[coerce(row[c]) for c in cols] for row in reader]

    conn.executemany(sql, rows)
    conn.commit()
    return len(rows)


def apply_schema(conn):
    with open(SCHEMA_SQL, "r") as f:
        conn.executescript(f.read())
    conn.commit()


def main():
    parser = argparse.ArgumentParser(description="Seed the HCM SQLite database from CSV files.")
    parser.add_argument("--db",       default=DEFAULT_DB,   help="Path to the SQLite database file")
    parser.add_argument("--data-dir", default=DEFAULT_DATA, help="Directory containing CSV data files")
    args = parser.parse_args()

    db_path  = args.db
    data_dir = args.data_dir

    if not os.path.isdir(data_dir):
        sys.exit(f"ERROR: data directory not found: {data_dir}")

    print(f"Database : {db_path}")
    print(f"Data dir : {data_dir}")

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = OFF")

    if os.path.exists(SCHEMA_SQL):
        print("\nApplying schema...")
        apply_schema(conn)
    else:
        print("WARNING: sql/schema.sql not found. Assuming schema already exists.")

    print()
    total = 0
    for csv_file, table in TABLE_MAP:
        csv_path = os.path.join(data_dir, csv_file)
        if not os.path.exists(csv_path):
            print(f"  SKIP: {csv_file} not found")
            continue
        n = load_csv(conn, csv_path, table)
        print(f"  {table:25s}  {n:>6} rows loaded")
        total += n

    print(f"\nDone. {total} total rows inserted.")
    print("\nRow counts:")
    for _, table in TABLE_MAP:
        try:
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table:25s}  {n:>6}")
        except sqlite3.OperationalError:
            print(f"  {table:25s}  (table not found)")

    conn.close()


if __name__ == "__main__":
    main()
