# Dreamscape - Claude Context

## Project Overview
Dream search engine with BM25 full-text search, vector search, hybrid search, Gemini-powered psychoanalysis, and CRUD operations. Data collected from Reddit via scheduled PushShift scraper.

**Stack:** Flutter (web) + Firebase Functions (Python) + Cloud SQL (PostgreSQL + pgvector)

## Infrastructure

| Component | Value |
|-----------|-------|
| GCloud Project | `dreamscape-f5bcc` |
| Cloud SQL Instance | `dreamscape-f5bcc:europe-west3:dreamscape` |
| Database | `dreamscape` |
| Table | `dreamscape` |
| Functions Region | `europe-west3` (all functions) |

## Key Files

### Flutter (`lib/`)
- `main.dart` - App entry, bottom nav (Search/Dreams tabs), dark theme
- `pages/dreamscape_search.dart` - Liquid glass search UI with analyse button
- `pages/dreams_management.dart` - Liquid glass CRUD page (list/add/edit/delete)
- `services/dream_service.dart` - Firebase callable client with test invoker
- `models/search_result.dart` - Search result model with robust parsing
- `widgets/dream_form.dart` - Liquid glass add/edit form dialog
- `theme/colors.dart` - DreamscapeColors palette
- `widgets/liquid_glass_container.dart` - Frosted glass widget

### Firebase Functions (`functions/`)
- `main.py` - All endpoints (search, CRUD, analyse, count, random, Reddit scraper)
- `core/search.py` - SearchParams, 4 search modes (indexed, full_scan, vector, hybrid)
- `core/llm.py` - Gemini client, embed_txt(), embed_dreams(), analyse_dream_text()
- `core/db_utils.py` - Cloud SQL connection pooling via pg8000
- `core/sql.py` - add_dreams_to_sql(), delete_dream_from_sql()
- `core/dream.py` - Dream dataclass with to_db_insert(), from_response()
- `core/reddit.py` - PushShift Reddit scraper
- `core/firebase.py` - Firestore metadata cache

### Tests
- `test_py/test_rest_api.py` - 21 REST API integration tests
- `test_py/run_pipeline.py` - Full deploy-and-test pipeline
- `test/models/search_result_test.dart` - 11 model tests
- `test/services/dream_service_test.dart` - 13 service tests
- `test/widgets/dream_form_test.dart` - 5 widget tests

### Docs (`docs/`)
- `reference/dreamscape-functions.md` - Function contracts (inputs, outputs, errors)
- `architecture/dreamscape-search.md` - Search pipeline architecture
- `how-to/dreamscape-deploy-test.md` - Deploy and test workflow

## Database Schema

```sql
CREATE TABLE dreamscape (
    dream_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title TEXT NOT NULL DEFAULT '',
    body TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL,
    author TEXT NOT NULL DEFAULT '',
    score INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    nsfw BOOLEAN NOT NULL DEFAULT FALSE,
    embedding VECTOR(768),
    content_length INTEGER NOT NULL DEFAULT 0,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    text_tokens TSVECTOR,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- GIN index on text_tokens for full-text search
-- IVFFlat index on embedding for vector search
-- Trigger: update_dream_search_fields() on INSERT/UPDATE
```

## Firebase Secrets (configured)
- `INSTANCE_CONNECTION_NAME`
- `DB_USER`, `DB_PASS`, `DB_NAME`
- `GEMINI_API_KEY`

All functions declare secrets in their decorators via `secrets=_DB_SECRETS` or `secrets=_ALL_SECRETS`.

## Common Commands

```bash
# Full pipeline (deploy + all tests)
python test_py/run_pipeline.py

# Deploy functions
firebase deploy --only functions

# Run REST API tests
pytest test_py/test_rest_api.py -v

# Run Flutter tests
flutter test

# Run Flutter
flutter run -d chrome

# Analyze code
flutter analyze
```

## Search Modes
- **indexed**: PostgreSQL tsvector + GIN index, ts_rank() scoring
- **full_scan**: Two-pass BM25 with configurable k1/b/batch_size
- **vector**: Gemini embedding-001 (768d) + pgvector cosine distance
- **hybrid**: Blends indexed + vector with alpha=0.5

## API Patterns
All Flutter-facing functions use `@https_fn.on_call`. DreamService methods return `Map<String, dynamic>` with either data or `{'error': 'message'}`. The `_testCallableInvoker` pattern enables unit testing without Firebase.
