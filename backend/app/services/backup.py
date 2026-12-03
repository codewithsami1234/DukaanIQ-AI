"""Copy a SQLite shop file. This does not open the live shop database by itself."""

import sqlite3
from pathlib import Path


def backup_sqlite(source: Path, dest: Path) -> None:
    """Write a consistent copy. The destination must be a different file."""
    source_path = source.resolve()
    dest_path = dest.resolve()
    if source_path == dest_path:
        raise ValueError("Choose a different file for the backup.")
    if not source_path.is_file():
        raise ValueError("The database file to back up does not exist.")
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    source_conn = sqlite3.connect(source_path)
    dest_conn = sqlite3.connect(dest_path)
    try:
        source_conn.backup(dest_conn)
    finally:
        dest_conn.close()
        source_conn.close()


def restore_sqlite(backup: Path, dest: Path) -> None:
    """Replace dest with the backup copy. Both paths must be disposable files."""
    backup_sqlite(backup, dest)
