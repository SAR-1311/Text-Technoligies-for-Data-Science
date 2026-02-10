# Dreamscape - Claude Context

## Project Overview
Dream search engine with BM25 full-text search, Gemini-powered psychoanalysis, and CRUD operations.

**Stack:** Flutter (web) + Firebase Functions (Python) + Cloud SQL (PostgreSQL)

## Infrastructure

| Component | Value |
|-----------|-------|
| GCloud Project | `dreamscape-f5bcc` |
| Cloud SQL Instance | `dreamscape-f5bcc:europe-west3:dreamscape` |
| Database | `dreamscape` |
| Table | `dreamscape` |
| Functions Region | `europe-west3` (except Gemini: `europe-west4`) |

## Key Files

### Flutter (`lib/`)
- `main.dart` - App entry, bottom nav (Search/Dreams tabs)
- `pages/dreamscape_search.dart` - Google-style search UI with analyse button
- `pages/dreams_management.dart` - CRUD page (list/add/edit/delete)
- `services/dream_service.dart` - API client for all Firebase functions
- `models/search_result.dart` - Search result model
- `widgets/dream_form.dart` - Reusable add/edit form

### Firebase Functions (`functions/`)
- `main.py` - All function endpoints:
  - `bm25_search` (europe-west3) - Full-text search
  - `analyse_dream` (europe-west4) - Gemini psychoanalysis
  - `add_dream`, `update_dream`, `delete_dream`, `get_dream`, `list_dreams` (europe-west3)
- `bm25.py` - BM25 search with tsvector indexing
- `db_utils.py` - Cloud SQL connection pooling (pg8000 driver)

### Infrastructure (`infra/`)
- `clean_start.py` - Master setup script (`--all`, `--db-only`, `--import-only`, `--deploy`)
- `setup_database.py` - Creates table, GIN index, tsvector trigger
- `import_dreams.py` - Imports from `data/dreams.csv`
- `config.py` - Project/instance configuration

### Data
- `data/dreams.csv` - ~98 dreams (columns: `dreamId`, `text`)

## Database Schema

```sql
CREATE TABLE dreamscape (
    dream_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    text TEXT NOT NULL,
    text_tokens TSVECTOR,  -- Auto-populated by trigger
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- GIN index on text_tokens for fast full-text search
-- Trigger: update_text_tokens() runs on INSERT/UPDATE
```

## Firebase Secrets (configured)
- `INSTANCE_CONNECTION_NAME`
- `DB_USER`, `DB_PASS`, `DB_NAME`
- `GEMINI_API_KEY`

## Common Commands

```bash
# Infrastructure setup
cd infra && pip install -r requirements.txt
python clean_start.py --all

# Deploy functions
cd functions && firebase deploy --only functions

# Run Flutter
flutter run -d chrome

# Analyze code
flutter analyze
```

## Search Implementation
Uses PostgreSQL tsvector with GIN index for O(1) term lookups. The `bm25_search_indexed()` function in `bm25.py` uses `ts_rank()` for relevance scoring. Trigger auto-updates `text_tokens` on write.

## API Patterns
All functions use Firebase callable pattern. DreamService methods return `Map<String, dynamic>` with either data or `{'error': 'message'}`.

Gemini analysis uses `europe-west4` region (separate from other functions) due to model availability.
