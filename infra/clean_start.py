#!/usr/bin/env python3
"""
Complete clean start for Dreamscape infrastructure.

Usage:
    python clean_start.py --all           # Full setup
    python clean_start.py --db-only       # Just database schema
    python clean_start.py --import-only   # Just import data
    python clean_start.py --deploy        # Deploy functions
    python clean_start.py --verify        # Verify setup only
"""

import argparse
import os
import sys
import getpass

from google.cloud.sql.connector import Connector

from config import INSTANCE_CONNECTION_NAME, DATABASE_NAME, DREAMS_CSV_PATH
from setup_database import setup_database, verify_schema
from import_dreams import import_dreams, verify_import, get_dream_count
from deploy_functions import deploy_functions


def get_credentials():
    """Get database credentials from environment or prompt."""
    db_user = os.environ.get("DB_USER")
    db_pass = os.environ.get("DB_PASS")

    if not db_user:
        db_user = input("Database user: ")
    if not db_pass:
        db_pass = getpass.getpass("Database password: ")

    return db_user, db_pass


def connect(connector: Connector, db_user: str, db_pass: str):
    """Connect to Cloud SQL database."""
    print(f"\nConnecting to {INSTANCE_CONNECTION_NAME}...")
    return connector.connect(
        instance_connection_string=INSTANCE_CONNECTION_NAME,
        driver="pg8000",
        user=db_user,
        password=db_pass,
        db=DATABASE_NAME,
    )


def main():
    parser = argparse.ArgumentParser(
        description="Complete clean start for Dreamscape infrastructure",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument("--all", action="store_true",
                        help="Full setup: reset DB, import data, deploy functions")
    parser.add_argument("--db-only", action="store_true",
                        help="Only reset database schema")
    parser.add_argument("--import-only", action="store_true",
                        help="Only import dreams from CSV")
    parser.add_argument("--deploy", action="store_true",
                        help="Only deploy Firebase functions")
    parser.add_argument("--verify", action="store_true",
                        help="Only verify current setup")
    parser.add_argument("--no-deploy", action="store_true",
                        help="Skip function deployment in --all mode")
    parser.add_argument("--csv", default=DREAMS_CSV_PATH,
                        help="Path to dreams CSV file")

    args = parser.parse_args()

    # Default to --all if no specific action
    if not any([args.all, args.db_only, args.import_only, args.deploy, args.verify]):
        parser.print_help()
        print("\nNo action specified. Use --all for full setup.")
        sys.exit(1)

    # Deploy only doesn't need DB connection
    if args.deploy and not (args.all or args.db_only or args.import_only or args.verify):
        print("=" * 60)
        print("DEPLOYING FIREBASE FUNCTIONS")
        print("=" * 60)
        success = deploy_functions()
        sys.exit(0 if success else 1)

    # Get credentials and connect
    db_user, db_pass = get_credentials()
    connector = Connector()

    try:
        conn = connect(connector, db_user, db_pass)
        print("Connected successfully.\n")

        # Verify only
        if args.verify:
            print("=" * 60)
            print("VERIFYING SETUP")
            print("=" * 60)

            schema_ok = verify_schema(conn)
            import_ok = verify_import(conn)

            if schema_ok and import_ok:
                print("\nAll verifications passed!")
                sys.exit(0)
            else:
                print("\nVerification failed.")
                sys.exit(1)

        # Database schema only
        if args.db_only:
            print("=" * 60)
            print("SETTING UP DATABASE SCHEMA")
            print("=" * 60)
            setup_database(conn, drop_existing=True)
            verify_schema(conn)
            sys.exit(0)

        # Import only
        if args.import_only:
            print("=" * 60)
            print("IMPORTING DREAMS")
            print("=" * 60)
            import_dreams(conn, csv_path=args.csv, clear_existing=True)
            verify_import(conn)
            sys.exit(0)

        # Full setup
        if args.all:
            print("=" * 60)
            print("DREAMSCAPE CLEAN START")
            print("=" * 60)

            # Step 1: Reset database schema
            print("\n--- Step 1: Reset Database Schema ---")
            setup_database(conn, drop_existing=True)

            if not verify_schema(conn):
                print("Schema setup failed!")
                sys.exit(1)

            # Step 2: Import dreams
            print("\n--- Step 2: Import Dreams ---")
            count = import_dreams(conn, csv_path=args.csv, clear_existing=False)

            if not verify_import(conn):
                print("Import verification failed!")
                sys.exit(1)

            # Step 3: Deploy functions (optional)
            if not args.no_deploy:
                print("\n--- Step 3: Deploy Firebase Functions ---")
                if not deploy_functions():
                    print("Warning: Function deployment failed.")
                    print("You can deploy manually with: cd functions && firebase deploy --only functions")
            else:
                print("\n--- Step 3: Skipping Function Deployment (--no-deploy) ---")

            # Summary
            print("\n" + "=" * 60)
            print("CLEAN START COMPLETE")
            print("=" * 60)
            print(f"  - Database schema: OK")
            print(f"  - Dreams imported: {get_dream_count(conn)}")
            print(f"  - Functions: {'Deployed' if not args.no_deploy else 'Skipped'}")
            print("\nYou can now run the Flutter app with: flutter run -d chrome")

    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)
    finally:
        if 'conn' in locals():
            conn.close()
        connector.close()


if __name__ == "__main__":
    main()
