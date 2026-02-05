#!/usr/bin/env python3
"""Set up the dreamscape database schema with tsvector indexing."""

from config import TABLE_NAME


def setup_database(conn, drop_existing: bool = False) -> None:
    """
    Create the dreamscape table with:
    - UUID primary key
    - text column for dream content
    - text_tokens tsvector for full-text search
    - GIN index for fast lookups
    - Trigger to auto-update tsvector

    Args:
        conn: Database connection
        drop_existing: If True, drop existing table first
    """
    cur = conn.cursor()

    try:
        if drop_existing:
            print(f"Dropping existing table '{TABLE_NAME}' if exists...")
            cur.execute(f"DROP TABLE IF EXISTS {TABLE_NAME} CASCADE;")
            conn.commit()

        print(f"Creating table '{TABLE_NAME}'...")
        cur.execute(f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                dream_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                text TEXT NOT NULL,
                text_tokens TSVECTOR,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()

        print("Creating GIN index for full-text search...")
        cur.execute(f"""
            CREATE INDEX IF NOT EXISTS idx_{TABLE_NAME}_text_tokens
            ON {TABLE_NAME} USING GIN(text_tokens);
        """)
        conn.commit()

        print("Creating trigger function for auto-updating text_tokens...")
        cur.execute("""
            CREATE OR REPLACE FUNCTION update_text_tokens()
            RETURNS TRIGGER AS $$
            BEGIN
                NEW.text_tokens = to_tsvector('english', NEW.text);
                NEW.updated_at = CURRENT_TIMESTAMP;
                RETURN NEW;
            END;
            $$ LANGUAGE plpgsql;
        """)
        conn.commit()

        print("Creating trigger on INSERT and UPDATE...")
        cur.execute(f"""
            DROP TRIGGER IF EXISTS {TABLE_NAME}_text_tokens_trigger ON {TABLE_NAME};
        """)
        cur.execute(f"""
            CREATE TRIGGER {TABLE_NAME}_text_tokens_trigger
            BEFORE INSERT OR UPDATE ON {TABLE_NAME}
            FOR EACH ROW EXECUTE FUNCTION update_text_tokens();
        """)
        conn.commit()

        print("Database schema setup complete.")

    finally:
        cur.close()


def verify_schema(conn) -> bool:
    """Verify the database schema is correctly set up."""
    cur = conn.cursor()

    try:
        # Check table exists
        cur.execute(f"""
            SELECT EXISTS (
                SELECT FROM information_schema.tables
                WHERE table_name = '{TABLE_NAME}'
            );
        """)
        table_exists = cur.fetchone()[0]

        if not table_exists:
            print(f"Table '{TABLE_NAME}' does not exist.")
            return False

        # Check columns
        cur.execute(f"""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_name = '{TABLE_NAME}';
        """)
        columns = {row[0]: row[1] for row in cur.fetchall()}

        required_columns = ['dream_id', 'text', 'text_tokens', 'created_at', 'updated_at']
        for col in required_columns:
            if col not in columns:
                print(f"Missing column: {col}")
                return False

        # Check GIN index
        cur.execute(f"""
            SELECT indexname, indexdef FROM pg_indexes
            WHERE tablename = '{TABLE_NAME}';
        """)
        indexes = cur.fetchall()
        
        gin_index_found = False
        for idx_name, idx_def in indexes:
            if 'gin' in idx_def.lower() and 'text_tokens' in idx_def.lower():
                gin_index_found = True
                break

        if not gin_index_found:
            print("GIN index not found.")
            print("Available indexes:")
            for idx_name, idx_def in indexes:
                print(f"  - {idx_name}: {idx_def}")
            return False

        # Check trigger
        cur.execute(f"""
            SELECT trigger_name FROM information_schema.triggers
            WHERE event_object_table = '{TABLE_NAME}';
        """)
        trigger = cur.fetchone()

        if not trigger:
            print("Trigger not found.")
            return False

        print("Schema verification passed.")
        return True

    finally:
        cur.close()


if __name__ == "__main__":
    import argparse
    from google.cloud.sql.connector import Connector
    import os

    parser = argparse.ArgumentParser(description="Set up Dreamscape database schema")
    parser.add_argument("--drop", action="store_true", help="Drop existing table first")
    parser.add_argument("--verify-only", action="store_true", help="Only verify schema, don't create")
    args = parser.parse_args()

    from config import INSTANCE_CONNECTION_NAME, DATABASE_NAME, DB_USER, DB_PASS

    # Get credentials from environment or prompt
    db_user = DB_USER
    db_pass = DB_PASS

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
            verify_schema(conn)
        else:
            setup_database(conn, drop_existing=args.drop)
            verify_schema(conn)
    finally:
        conn.close()
        connector.close()
