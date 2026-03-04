# Changelog

All notable changes to Dreamscape will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Comprehensive test suite for all components
- CI/CD pipeline configuration
- API documentation (API.md)
- Testing guide (TESTING.md)
- Contributing guidelines (CONTRIBUTING.md)

### Fixed

#### 2026-02-27 — Related Dreams Graph feature

**Files created:**
- `lib/pages/dream_graph_page.dart` — Full-screen force-directed graph page with CustomPainter physics simulation, glassmorphic node rendering, side detail panel, and pivot animation
- `lib/models/graph_node.dart` — GraphNode data class with mutable physics fields (position, velocity, opacity)

**Files modified:**
- `functions/main.py` — Added `find_related_dreams` callable endpoint using pgvector CROSS JOIN subquery for semantic similarity
- `lib/services/dream_service.dart` — Added `findRelatedDreams()` method
- `lib/pages/dreamscape_search.dart` — Added "Explore" graph button to each search result card

**Feature summary:** From any search result, tap "Explore" to open a full-screen force-directed graph. The root dream (pink orchid center node) is connected to its 8 most semantically similar dreams (pgvector cosine distance). Nodes spawn from center and animate outward via force-directed physics. Tapping a node shows a glassmorphic side panel with snippet, similarity %, Analyse button, and an "Explore →" pivot button that re-centers the graph on that dream.

---

#### 2026-02-27 — `get_newest_dreams` timeout fix
**File:** `functions/core/reddit.py` — `fetch_old_dreams()`

**Bug 1: No HTTP timeout on external API call**
- `requests.get(base_url, params=params)` had no `timeout` parameter
- If `pullpush.io` was slow or unresponsive, the call hung indefinitely, silently consuming the 180s Firebase function timeout with no error logged
- **Fix:** Added `timeout=30` to the `requests.get` call (line 42)

**Bug 2: Infinite pagination loop when an entire batch fails to parse**
- The `before` cursor (used for paginating Reddit posts) was only advanced inside the `for` loop when a dream was *successfully* appended
- If all 50 posts in a batch failed to parse (malformed data, missing fields), `before` never changed
- The next API call re-fetched the exact same batch → same failures → infinite loop with 3s sleeps until Firebase killed the function at 180s
- **Fix:** Compute `next_before = min(created_utc) - 1` from the raw batch *before* the parsing loop, then assign `before = next_before` after the loop (lines 54-55, 77). Pagination now always advances regardless of parse failures.

## [0.1.0] - 2024-02-05

### Added
- Initial project setup
- BM25 full-text search with PostgreSQL tsvector indexing
- Firebase Cloud Functions for all API endpoints
- Gemini AI-powered dream psychoanalysis
- Flutter web application with Material 3 design
- CRUD operations for dream management
- Infrastructure setup scripts
- Database schema with auto-updating tsvector trigger
- GIN index for optimized search performance
- Connection pooling for Firebase Functions
- Sample dream dataset (~98 dreams)

### Features

#### Search
- BM25 ranking algorithm implementation
- PostgreSQL full-text search integration
- Query tokenization with stopword removal
- Top-K results with relevance scoring
- Indexed search for O(log n) performance
- Snippet generation for search results

#### CRUD Operations
- Add new dreams
- Update existing dreams
- Delete dreams
- Get single dream by ID
- List dreams with pagination
- UUID-based dream identification

#### AI Analysis
- Gemini 2.0 Flash integration
- Emotional tone analysis
- Symbol and theme identification
- Real-life trigger suggestions
- Journaling prompts generation
- Grounding suggestions
- Medical disclaimer included

#### UI/UX
- Google-style search interface
- Bottom navigation (Search/Dreams tabs)
- Expandable search results
- Inline psychoanalysis button
- Dream management interface
- Add/edit/delete dream functionality
- Material 3 theming
- Roboto font family

### Infrastructure
- Cloud SQL (PostgreSQL) database
- Firebase Cloud Functions (Python 3.11)
- Automated database setup scripts
- CSV dream import utility
- Clean start script for full reset
- Deployment automation
- Secret management via Firebase

### Database
- `dreamscape` table with UUID primary keys
- Automatic `text_tokens` tsvector generation
- GIN index on `text_tokens` for fast search
- Timestamp tracking (`created_at`, `updated_at`)
- Trigger-based token updates

### Configuration
- Project: `dreamscape-f5bcc`
- Primary region: `europe-west3`
- Gemini region: `europe-west4`
- Firebase secrets for credentials
- Environment variable support

## [0.0.1] - 2024-01-15

### Added
- Initial repository structure
- Basic Flutter project scaffold
- Firebase project configuration
- README documentation

## Version History Details

### Infrastructure Versions

| Component | Version | Notes |
|-----------|---------|-------|
| Flutter | 3.x | Latest stable |
| Python | 3.11+ | For Firebase Functions |
| PostgreSQL | 14+ | Cloud SQL |
| Firebase Functions | Gen 2 | Python runtime |
| Gemini API | 2.0-flash | For analysis |

### API Versions

#### v1 (Current)

**Endpoints:**
- `bm25_search` - Full-text search
- `analyse_dream` - AI analysis
- `add_dream` - Create dream
- `update_dream` - Update dream
- `delete_dream` - Delete dream
- `get_dream` - Fetch dream
- `list_dreams` - List with pagination

**Models:**
- SearchResult (dreamId, score, snippet)
- Dream (dreamId, text, created_at, updated_at)
- Analysis (dream_id, analysis, disclaimer)

### Breaking Changes

None yet (initial release).

### Deprecations

None yet.

### Security Updates

#### [0.1.0]
- Firebase secrets for database credentials
- Cloud SQL Connector for secure connections
- No client-side API keys exposed

### Performance Improvements

#### [0.1.0]
- Connection pooling in db_utils.py (10-minute TTL)
- Skipped health checks for fresh connections (<30s)
- GIN index for O(log n) search performance
- Batch processing in BM25 full-scan mode
- Memory optimization (256-512 MB per function)
- Max instances configuration (10 per function)

### Bug Fixes

None yet (initial release).

### Known Issues

1. **No user authentication**: All dreams are currently public
2. **No rate limiting**: Functions can be called without restrictions
3. **No input sanitization**: Potential XSS vulnerability in dream text
4. **Large dreams**: No text length limit on dream input
5. **Gemini quota**: No handling of API quota limits
6. **Cold starts**: 2-5 second delay on first function call

## Migration Guides

### Migrating to v0.1.0

This is the initial release, no migration needed.

## Future Roadmap

### Planned Features

#### v0.2.0
- [ ] Firebase Authentication integration
- [ ] User-specific dream storage
- [ ] User profiles and settings
- [ ] Dream sharing functionality
- [ ] Social features (likes, comments)

#### v0.3.0
- [ ] Advanced search filters
- [ ] Date range filtering
- [ ] Category/tag system
- [ ] Dream journaling features
- [ ] Export functionality (PDF, JSON)

#### v0.4.0
- [ ] Mobile applications (iOS/Android)
- [ ] Push notifications
- [ ] Offline support
- [ ] Dream pattern analysis
- [ ] Mood tracking integration

#### v0.5.0
- [ ] GraphQL API
- [ ] Real-time updates (WebSocket)
- [ ] Collaborative dream interpretation
- [ ] Dream visualization tools
- [ ] Statistics dashboard

### Under Consideration

- Dream similarity search (vector embeddings)
- Multi-language support (i18n)
- Voice input for dreams
- Dream audio recording
- Dream image generation
- Recurring dream detection
- Sleep data integration
- Lucid dreaming tools

## Support

For questions, issues, or contributions:

1. Check existing documentation
2. Search closed issues
3. Open a new issue with details
4. Follow contribution guidelines

## Contributors

- Project Team

## License

Private project. All rights reserved.

---

## Versioning Policy

We use [Semantic Versioning](https://semver.org/):

- **MAJOR** version: Incompatible API changes
- **MINOR** version: Backwards-compatible functionality
- **PATCH** version: Backwards-compatible bug fixes

## Release Process

1. Update CHANGELOG.md with changes
2. Bump version in pubspec.yaml
3. Tag release in git: `git tag v0.1.0`
4. Deploy functions: `firebase deploy --only functions`
5. Deploy web app: `flutter build web && firebase deploy --only hosting`
6. Create GitHub release with notes

## Changelog Categories

- **Added**: New features
- **Changed**: Changes in existing functionality
- **Deprecated**: Soon-to-be removed features
- **Removed**: Removed features
- **Fixed**: Bug fixes
- **Security**: Security updates
- **Performance**: Performance improvements

## Links

- [Repository](https://github.com/your-org/dreamscape)
- [Documentation](README.md)
- [API Reference](API.md)
- [Testing Guide](TESTING.md)
- [Contributing](CONTRIBUTING.md)
