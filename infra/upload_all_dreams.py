#!/usr/bin/env python3
"""
Clean dreams.csv by removing numeric prefixes and upload to database.
"""

import csv
import re
import os
import sys
import pg8000.native
from google.cloud.sql.connector import Connector

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))
import config

def get_db_connection():
    """Create database connection."""
    connector = Connector()
    
    conn = connector.connect(
        config.INSTANCE_CONNECTION_NAME,
        "pg8000",
        user=config.DB_USER,
        password=config.DB_PASS,
        db=config.DATABASE_NAME
    )
    
    return conn

def clean_dream_text(text):
    """Remove numeric prefixes like '001 ', '035 ', etc. from dream text."""
    # Pattern: starts with digits followed by space
    # Examples: "001 ", "035 ", "2. "
    text = text.strip()

    # Remove patterns like "2. " at the start
    text = re.sub(r'^\d+\.\s+', '', text)
    
    # Remove patterns like "001 " at the start
    text = re.sub(r'^\d{3}\s+', '', text)

    # Remove quotes that wrap the entire text
    text = re.sub(r'^"(.+)"$', r'\1', text)

    # Remove patterns like "001 " at the start
    text = re.sub(r'^\d{3}\s+', '', text)
    
    return text.strip()

def upload_all_dreams(csv_path, clear_existing=False, limit=None):
    """Upload all dreams from CSV to database after cleaning."""
    
    print(f"\n{'='*60}")
    print("DREAMSCAPE - UPLOAD ALL DREAMS (CLEANED)")
    print(f"{'='*60}\n")
    
    # Connect to database
    print("Connecting to database...")
    conn = get_db_connection()
    cursor = conn.cursor()
    
    try:
        # Clear existing dreams if requested
        if clear_existing:
            print("Clearing existing dreams...")
            cursor.execute("DELETE FROM dreamscape;")
            conn.commit()
            print("✓ Existing dreams cleared")
        
        # Read and process CSV
        print(f"\nReading dreams from: {csv_path}")
        
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            dreams_to_insert = []
            skipped = 0
            
            for row in reader:
                text = row.get('text', '').strip()
                
                if not text:
                    skipped += 1
                    continue
                
                # Clean the text
                cleaned_text = clean_dream_text(text)
                
                if cleaned_text:
                    dreams_to_insert.append((cleaned_text,))
                else:
                    skipped += 1

                if limit and len(dreams_to_insert) >= limit:
                    break
        
        # Insert dreams in batches
        print(f"\nInserting {len(dreams_to_insert)} dreams...")
        batch_size = 100
        inserted = 0
        
        for i in range(0, len(dreams_to_insert), batch_size):
            batch = dreams_to_insert[i:i + batch_size]
            cursor.executemany(
                "INSERT INTO dreamscape (text) VALUES (%s);",
                batch
            )
            inserted += len(batch)
            print(f"  Progress: {inserted}/{len(dreams_to_insert)} dreams inserted")
        
        conn.commit()
        
        # Verify count
        cursor.execute("SELECT COUNT(*) FROM dreamscape;")
        total = cursor.fetchone()[0]
        
        print(f"\n{'='*60}")
        print("UPLOAD COMPLETE")
        print(f"{'='*60}")
        print(f"Total dreams in database: {total}")
        print(f"Dreams inserted: {len(dreams_to_insert)}")
        print(f"Dreams skipped (empty): {skipped}")
        print(f"\n✓ All dreams uploaded successfully!")
        
    except Exception as e:
        conn.rollback()
        print(f"\n✗ Error: {e}")
        raise
    finally:
        cursor.close()
        conn.close()

if __name__ == '__main__':
    import argparse
    
    parser = argparse.ArgumentParser(description='Clean and upload all dreams')
    parser.add_argument('--csv', default='../data/dreams.csv', help='Path to dreams CSV')
    parser.add_argument('--clear', action='store_true', help='Clear existing dreams first')
    
    args = parser.parse_args()
    
    # Show sample cleaning
    samples = [
        "001 Nightmare in Cambodia...",
        "035 I am walking down the street...",
        "2. To Fly or Not to Fly",
        '"026 The dream takes place..."'
    ]
    
    print("\nSample text cleaning:")
    print("=" * 60)
    for sample in samples:
        cleaned = clean_dream_text(sample)
        print(f"Before: {sample[:50]}...")
        print(f"After:  {cleaned[:50]}...")
        print()
    
    input("Press Enter to proceed with upload...")
    
    upload_all_dreams(args.csv, args.clear, limit=100)
