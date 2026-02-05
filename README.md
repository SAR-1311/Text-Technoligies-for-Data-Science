# Dreamscape

A dream search engine with BM25 full-text search, AI-powered psychoanalysis, and dream management.

## Features

- **Search**: Google-style search interface with BM25 ranking via PostgreSQL tsvector
- **Psychoanalysis**: Gemini-powered dream interpretation with emotional tone, symbols, themes, and journaling prompts
- **CRUD**: Add, edit, delete, and browse dreams with pagination

## Architecture

```
┌─────────────────┐     ┌──────────────────────┐     ┌─────────────────┐
│  Flutter Web    │────▶│  Firebase Functions  │────▶│  Cloud SQL      │
│  (Material 3)   │     │  (Python 3.11)       │     │  (PostgreSQL)   │
└─────────────────┘     └──────────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌──────────────┐
                        │ Gemini 2.0   │
                        │ (Analysis)   │
                        └──────────────┘
```

## Project Structure

```
app/
├── lib/                          # Flutter app
│   ├── main.dart                 # Entry point, navigation
│   ├── pages/
│   │   ├── dreamscape_search.dart    # Search UI
│   │   └── dreams_management.dart    # CRUD UI
│   ├── services/
│   │   └── dream_service.dart    # Firebase API client
│   ├── models/
│   │   └── search_result.dart    # Data models
│   └── widgets/
│       └── dream_form.dart       # Add/edit form
├── functions/                    # Firebase Functions
│   ├── main.py                   # Function endpoints
│   ├── bm25.py                   # Search implementation
│   ├── db_utils.py               # Database connection
│   └── requirements.txt
├── infra/                        # Infrastructure scripts
│   ├── clean_start.py            # Master setup script
│   ├── setup_database.py         # Schema creation
│   ├── import_dreams.py          # Data import
│   └── config.py                 # Configuration
├── data/
│   └── dreams.csv                # Dream corpus (~98 dreams)
└── CLAUDE.md                     # AI assistant context
```

## Quick Start

### Prerequisites

- Flutter SDK
- Python 3.11+
- Google Cloud SDK (`gcloud`)
- Firebase CLI (`firebase-tools`)

### 1. Infrastructure Setup

```bash
# Authenticate with Google Cloud
gcloud auth login
gcloud auth application-default login

# Set up database and import dreams
cd infra
pip install -r requirements.txt
export DB_USER="your_username"
export DB_PASS="your_password"
python clean_start.py --all
```

### 2. Deploy Functions

```bash
cd functions
firebase deploy --only functions
```

### 3. Run Flutter App

```bash
flutter run -d chrome
```

## API Endpoints

All functions are Firebase Callable (HTTPS):

| Function | Region | Description |
|----------|--------|-------------|
| `bm25_search` | europe-west3 | Full-text search with BM25 ranking |
| `analyse_dream` | europe-west4 | Gemini psychoanalysis |
| `add_dream` | europe-west3 | Create new dream |
| `update_dream` | europe-west3 | Update dream text |
| `delete_dream` | europe-west3 | Delete dream |
| `get_dream` | europe-west3 | Get single dream by ID |
| `list_dreams` | europe-west3 | Paginated dream list |

### Example: Search

```dart
final results = await DreamService.search("flying mountains");
// Returns List<SearchResult> with dreamId, score, snippet
```

### Example: Analyse

```dart
final analysis = await DreamService.analyseDream(dreamId);
// Returns {analysis: "...", disclaimer: "...", dream_id: "..."}
```

## Database Schema

```sql
CREATE TABLE dreamscape (
    dream_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    text TEXT NOT NULL,
    text_tokens TSVECTOR,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- GIN index for fast full-text search
CREATE INDEX idx_dreamscape_text_tokens ON dreamscape USING GIN(text_tokens);

-- Auto-update tsvector on INSERT/UPDATE
CREATE TRIGGER dreamscape_text_tokens_trigger
BEFORE INSERT OR UPDATE ON dreamscape
FOR EACH ROW EXECUTE FUNCTION update_text_tokens();
```

## Configuration

### Firebase Secrets

Set via Firebase Console or CLI:

```bash
firebase functions:secrets:set INSTANCE_CONNECTION_NAME
firebase functions:secrets:set DB_USER
firebase functions:secrets:set DB_PASS
firebase functions:secrets:set DB_NAME
firebase functions:secrets:set GEMINI_API_KEY
```

### Environment Variables

For local infrastructure scripts:

```bash
export DB_USER="postgres"
export DB_PASS="your_password"
```

## Development

### Flutter

```bash
# Run with hot reload
flutter run -d chrome

# Analyze code
flutter analyze

# Format code
dart format lib/
```

### Functions

```bash
cd functions

# Local testing (requires emulator)
firebase emulators:start

# Deploy
firebase deploy --only functions
```

### Infrastructure

```bash
cd infra

# Full reset
python clean_start.py --all

# Database only
python clean_start.py --db-only

# Import only
python clean_start.py --import-only

# Verify setup
python clean_start.py --verify
```

## Search Algorithm

Uses PostgreSQL's built-in full-text search with tsvector:

1. **Indexing**: Dreams are tokenized and stored in `text_tokens` column via trigger
2. **Query**: User query is converted to tsquery with `&` (AND) between terms
3. **Ranking**: `ts_rank()` scores matches by term frequency
4. **Results**: Top-K results returned with snippets

The GIN index enables O(1) term lookups, avoiding full table scans.

## License

Private project.

## Documentation

- [API Reference](API.md) - Complete API documentation for all Firebase Functions
- [Testing Guide](TESTING.md) - Comprehensive testing documentation
- [Contributing](CONTRIBUTING.md) - Development guidelines and workflow
- [Changelog](CHANGELOG.md) - Version history and release notes
- [Test Status](TEST_STATUS.md) - Current status of test suite
- [Implementation Summary](IMPLEMENTATION_SUMMARY.md) - Overview of completed work

## Test Suite

The project includes a comprehensive test suite:

### Backend Tests (Python)
- **bm25.py**: 28 tests ✅ (100% passing)
- **db_utils.py**: 8 tests ⚠️ (needs Cloud SQL mock)
- **main.py**: 33 tests ⚠️ (needs Firebase Admin mock)

Run with:
```bash
cd functions
pytest tests/ -v
```

### Frontend Tests (Flutter)
- **Models**: 7 tests ✅ (100% passing)
- **Services**: Not yet implemented
- **Widgets**: Not yet implemented

Run with:
```bash
flutter test
```

See [TESTING.md](TESTING.md) for detailed testing guide.

