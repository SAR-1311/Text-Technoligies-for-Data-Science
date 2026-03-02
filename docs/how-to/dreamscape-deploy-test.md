# Dreamscape Deploy and Test

## Prerequisites

- Firebase CLI authenticated (`firebase login`)
- Python 3.11 with venv in `functions/venv/`
- Flutter SDK installed
- Firebase project set to `dreamscape-f5bcc`

## Quick Deploy

```bash
firebase deploy --only functions
```

## Full Pipeline

```bash
python test_py/run_pipeline.py
```

Runs in order:
1. `firebase deploy --only functions`
2. Wait 15 seconds for propagation
3. `pytest test_py/ -v` (21 REST API integration tests)
4. `flutter test` (29 unit tests)
5. `flutter analyze`
6. `flutter build web`

Fails fast on any step.

## Setting Up Functions venv

```bash
cd functions
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Firebase Secrets

Required secrets (set via `firebase functions:secrets:set`):

| Secret | Description |
|--------|-------------|
| INSTANCE_CONNECTION_NAME | Cloud SQL connection string |
| DB_USER | PostgreSQL username |
| DB_PASS | PostgreSQL password |
| DB_NAME | Database name |
| GEMINI_API_KEY | Google Gemini API key |

## Running Tests Independently

```bash
# REST API tests only (requires deployed functions)
pytest test_py/test_rest_api.py -v

# Flutter unit tests only
flutter test

# Flutter static analysis
flutter analyze
```

## Test Coverage

### REST API Tests (test_py/test_rest_api.py)
- BM25 search (basic, results, empty query, pagination)
- CRUD (add, get, update, delete, list)
- Dream analysis (valid, nonexistent)
- Random dream (success, uniqueness)
- Dream count (success, consistency, after-add)
- Error handling (invalid inputs, nonexistent IDs)

### Flutter Tests (test/)
- SearchResult model (11 tests): parsing, round-trip, edge cases
- DreamService (13 tests): all callable methods, error handling
- DreamForm widget (5 tests): render, validation, submit, loading, cancel
