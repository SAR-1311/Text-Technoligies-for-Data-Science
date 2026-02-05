# Dreamscape Infrastructure Scripts

Scripts for setting up and managing the Dreamscape database and Firebase functions.

## Prerequisites

1. **Google Cloud SDK** - Install and authenticate:
   ```bash
   gcloud auth login
   gcloud auth application-default login
   ```

2. **Python dependencies**:
   ```bash
   cd infra
   pip install -r requirements.txt
   ```

3. **Firebase CLI** (for function deployment):
   ```bash
   npm install -g firebase-tools
   firebase login
   ```

## Configuration

Database credentials can be set via environment variables:
```bash
export DB_USER="your_username"
export DB_PASS="your_password"
```

Or you'll be prompted when running the scripts.

## Usage

### Full Clean Start (Recommended)

Reset everything and start fresh:
```bash
python clean_start.py --all
```

Skip function deployment:
```bash
python clean_start.py --all --no-deploy
```

### Individual Operations

**Database Schema Only:**
```bash
python clean_start.py --db-only
# or
python setup_database.py --drop
```

**Import Dreams Only:**
```bash
python clean_start.py --import-only
# or
python import_dreams.py --clear
```

**Deploy Functions Only:**
```bash
python clean_start.py --deploy
# or
python deploy_functions.py
```

**Verify Setup:**
```bash
python clean_start.py --verify
```

### Individual Script Options

```bash
# Setup database
python setup_database.py --drop          # Drop and recreate table
python setup_database.py --verify-only   # Just verify schema

# Import dreams
python import_dreams.py --csv ../data/dreams.csv --clear  # Custom CSV path
python import_dreams.py --verify-only    # Just verify import

# Deploy functions
python deploy_functions.py --dir ../functions
```

## Database Schema

The `dreamscape` table:

| Column | Type | Description |
|--------|------|-------------|
| dream_id | UUID | Primary key, auto-generated |
| text | TEXT | Dream content |
| text_tokens | TSVECTOR | Auto-generated search tokens |
| created_at | TIMESTAMP | Record creation time |
| updated_at | TIMESTAMP | Last update time |

The `text_tokens` column is automatically populated by a trigger on INSERT/UPDATE using PostgreSQL's `to_tsvector('english', text)`.

A GIN index on `text_tokens` enables fast full-text search.

## Troubleshooting

**Connection timeout:**
- Ensure you've authenticated with `gcloud auth application-default login`
- Check that the Cloud SQL instance is running
- Verify your IP is allowed (or use Cloud SQL Proxy)

**Import fails:**
- Check the CSV file path is correct
- Ensure the CSV has `dreamId` and `text` columns
- Verify database schema exists (run `--db-only` first)

**Deployment fails:**
- Run `firebase login` to authenticate
- Check you have the correct project selected: `firebase use dreamscape-f5bcc`
