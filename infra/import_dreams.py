#!/usr/bin/env python3
"""Import dreams from CSV file to Cloud SQL."""

import csv
import uuid
from typing import Optional

from config import TABLE_NAME, DREAMS_CSV_PATH


def import_dreams(
    conn,
    csv_path: str = DREAMS_CSV_PATH,
    clear_existing: bool = False
) -> int:
    """
    Import dreams from CSV:
    - Parse dreamId and text from CSV
    - Generate new UUIDs
    - Insert into database
    - Trigger auto-populates text_tokens

    Args:
        conn: Database connection
        csv_path: Path to dreams CSV file
        clear_existing: If True, delete all existing dreams first

    Returns:
        Number of dreams imported
    """
    cur = conn.cursor()

    try:
        if clear_existing:
            print("Clearing existing dreams...")
            cur.execute(f"DELETE FROM {TABLE_NAME};")
            conn.commit()
            print("Existing dreams cleared.")

        # Read CSV file
        print(f"Reading dreams from {csv_path}...")
        dreams = []

        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                text = row.get('text', '').strip()
                if text:
                    dreams.append(text)

        print(f"Found {len(dreams)} dreams in CSV.")

        # Insert dreams
        inserted = 0
        for i, text in enumerate(dreams):
            dream_id = str(uuid.uuid4())
            try:
                cur.execute(
                    f"INSERT INTO {TABLE_NAME} (dream_id, text) VALUES (%s, %s);",
                    (dream_id, text)
                )
                inserted += 1
                if (i + 1) % 10 == 0:
                    print(f"  Inserted {i + 1}/{len(dreams)} dreams...")
            except Exception as e:
                print(f"  Error inserting dream {i}: {e}")

        conn.commit()
        print(f"Successfully imported {inserted} dreams.")
        return inserted

    finally:
        cur.close()


def get_dream_count(conn) -> int:
    """Get the total number of dreams in the database."""
    cur = conn.cursor()
    try:
        cur.execute(f"SELECT COUNT(*) FROM {TABLE_NAME};")
        return cur.fetchone()[0]
    finally:
        cur.close()


def verify_import(conn) -> bool:
    """Verify dreams were imported correctly with text_tokens populated."""
    cur = conn.cursor()

    try:
        # Check total count
        total = get_dream_count(conn)
        print(f"Total dreams in database: {total}")

        if total == 0:
            print("No dreams found in database.")
            return False

        # Check text_tokens are populated
        cur.execute(f"""
            SELECT COUNT(*) FROM {TABLE_NAME}
            WHERE text_tokens IS NOT NULL;
        """)
        with_tokens = cur.fetchone()[0]

        if with_tokens != total:
            print(f"Warning: Only {with_tokens}/{total} dreams have text_tokens populated.")
            return False

        # Sample a few dreams
        cur.execute(f"""
            SELECT dream_id, LEFT(text, 100) as snippet
            FROM {TABLE_NAME}
            LIMIT 3;
        """)
        samples = cur.fetchall()

        print("\nSample dreams:")
        for dream_id, snippet in samples:
            print(f"  {dream_id}: {snippet}...")

        print("\nImport verification passed.")
        return True

    finally:
        cur.close()


if __name__ == "__main__":
    import argparse
    from google.cloud.sql.connector import Connector
    import os

    parser = argparse.ArgumentParser(description="Import dreams from CSV")
    parser.add_argument("--csv", default=DREAMS_CSV_PATH, help="Path to dreams CSV")
    parser.add_argument("--clear", action="store_true", help="Clear existing dreams first")
    parser.add_argument("--verify-only", action="store_true", help="Only verify import, don't import")
    args = parser.parse_args()

    from config import INSTANCE_CONNECTION_NAME, DATABASE_NAME

    # Get credentials from environment or prompt
    db_user = os.environ.get("DB_USER")
    db_pass = os.environ.get("DB_PASS")

    if not db_user:
        db_user = input("Database user: ")
    if not db_pass:
        import getpass
        db_pass = getpass.getpass("Database password: ")

    connector = Connector()

    print(f"Connecting to {INSTANCE_CONNECTION_NAME}...")
    conn = connector.connect(
        instance_connection_string=INSTANCE_CONNECTION_NAME,
        driver="pg8000",
        user=db_user,
        password=db_pass,
        db=DATABASE_NAME,
    )

    try:
        if args.verify_only:
            verify_import(conn)
        else:
            import_dreams(conn, csv_path=args.csv, clear_existing=args.clear)
            verify_import(conn)
    finally:
        conn.close()
        connector.close()
