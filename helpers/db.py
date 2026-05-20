"""
helpers/db.py
Shared SQLite database connection for the HCM Genetics Database.

DB_PATH is read from the DB_PATH environment variable (set in .env).
Falls back to 'Team2.db' in the project root if the variable is not set.
"""

import os
import sqlite3

DB_PATH = os.environ.get("DB_PATH", "Team2.db")


def get_connection():
    """
    Opens a fresh connection to the SQLite database.
    Returns (connection, cursor).

    Always call cursor.close() and connection.close() when done,
    preferably in a try/finally block.
    """
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    return conn, cursor
