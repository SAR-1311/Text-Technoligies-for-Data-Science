# Dreamscape API Reference

Complete API documentation for all Firebase Cloud Functions and Flutter services.

## Table of Contents

- [Firebase Cloud Functions](#firebase-cloud-functions)
  - [Search Functions](#search-functions)
  - [CRUD Functions](#crud-functions)
  - [AI Functions](#ai-functions)
- [Flutter Service Layer](#flutter-service-layer)
- [Error Handling](#error-handling)
- [Rate Limits](#rate-limits)

## Firebase Cloud Functions

All functions are HTTPS callable functions deployed to Firebase. They use the Firebase Admin SDK and require authentication.

### Base Configuration

- **Project**: `dreamscape-f5bcc`
- **Regions**:
  - Standard functions: `europe-west3`
  - Gemini analysis: `europe-west4`
- **Authentication**: Firebase Authentication (optional for current setup)

### Search Functions

#### `bm25_search`

Full-text search using BM25 ranking algorithm with PostgreSQL tsvector indexing.

**Region**: `europe-west3`

**Request**:
```json
{
  "query": "flying over mountains",
  "top_k": 20
}
```

**Parameters**:
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `query` | string | Yes | - | Search query text |
| `top_k` | integer | No | 20 | Number of results (1-100) |

**Response** (Success):
```json
{
  "query": "flying over mountains",
  "query_tokens": ["flying", "mountains"],
  "method": "indexed_tsvector",
  "results": [
    {
      "dream_id": "550e8400-e29b-41d4-a716-446655440000",
      "score": 2.45,
      "snippet": "I dreamed I was flying over tall mountains..."
    }
  ]
}
```

**Response** (Error):
```json
{
  "error": "Query parameter is required and cannot be empty."
}
```

**Example (Dart)**:
```dart
final results = await DreamService.search("flying mountains");
// results is a List<SearchResult>
```

**Example (cURL)**:
```bash
curl -X POST https://europe-west3-dreamscape-f5bcc.cloudfunctions.net/bm25_search \
  -H "Content-Type: application/json" \
  -d '{"data": {"query": "flying mountains", "top_k": 10}}'
```

### CRUD Functions

#### `add_dream`

Add a new dream to the database.

**Region**: `europe-west3`

**Request**:
```json
{
  "text": "I dreamed I was flying over mountains with giant eagles..."
}
```

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `text` | string | Yes | Dream text content |

**Response** (Success):
```json
{
  "success": true,
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Dream added successfully."
}
```

**Response** (Error):
```json
{
  "error": "Text parameter is required and cannot be empty."
}
```

**Example (Dart)**:
```dart
final result = await DreamService.addDream("I dreamed about...");
if (result['success'] == true) {
  print('Dream added with ID: ${result['dream_id']}');
}
```

#### `update_dream`

Update an existing dream's text.

**Region**: `europe-west3`

**Request**:
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "text": "Updated dream text..."
}
```

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `dream_id` | string (UUID) | Yes | Dream ID to update |
| `text` | string | Yes | New dream text |

**Response** (Success):
```json
{
  "success": true,
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Dream updated successfully."
}
```

**Response** (Error):
```json
{
  "error": "Dream not found."
}
```

**Example (Dart)**:
```dart
await DreamService.updateDream(dreamId, "Updated text...");
```

#### `delete_dream`

Delete a dream from the database.

**Region**: `europe-west3`

**Request**:
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `dream_id` | string (UUID) | Yes | Dream ID to delete |

**Response** (Success):
```json
{
  "success": true,
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "message": "Dream deleted successfully."
}
```

**Response** (Error):
```json
{
  "error": "Dream not found."
}
```

**Example (Dart)**:
```dart
await DreamService.deleteDream(dreamId);
```

#### `get_dream`

Get a single dream by ID.

**Region**: `europe-west3`

**Request**:
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `dream_id` | string (UUID) | Yes | Dream ID to fetch |

**Response** (Success):
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "text": "I dreamed I was flying over mountains..."
}
```

**Response** (Error):
```json
{
  "error": "Dream not found."
}
```

**Example (Dart)**:
```dart
final dream = await DreamService.getDream(dreamId);
print(dream['text']);
```

#### `list_dreams`

List dreams with pagination.

**Region**: `europe-west3`

**Request**:
```json
{
  "limit": 20,
  "offset": 0
}
```

**Parameters**:
| Parameter | Type | Required | Default | Description |
|-----------|------|----------|---------|-------------|
| `limit` | integer | No | 20 | Results per page (1-100) |
| `offset` | integer | No | 0 | Results to skip (≥0) |

**Response** (Success):
```json
{
  "dreams": [
    {
      "dream_id": "550e8400-e29b-41d4-a716-446655440000",
      "text": "Full dream text...",
      "snippet": "Full dream text..." 
    }
  ],
  "total": 98,
  "limit": 20,
  "offset": 0
}
```

**Response** (Error):
```json
{
  "error": "limit must be between 1 and 100."
}
```

**Example (Dart)**:
```dart
final result = await DreamService.listDreams(limit: 20, offset: 0);
print('Total dreams: ${result['total']}');
for (var dream in result['dreams']) {
  print(dream['snippet']);
}
```

### AI Functions

#### `analyse_dream`

Analyze a dream using Google's Gemini AI model.

**Region**: `europe-west4` (Gemini availability)

**Request**:
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Parameters**:
| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `dream_id` | string (UUID) | Yes | Dream ID to analyze |

**Response** (Success):
```json
{
  "dream_id": "550e8400-e29b-41d4-a716-446655440000",
  "analysis": "**Emotional Tone:** This dream reflects anxiety and fear...\n\n**Key Symbols:**\n- Flying: desire for freedom...\n\n**Journaling Questions:**\n1. What areas of life feel uncertain?\n...",
  "disclaimer": "Note: This is a reflective interpretation for journaling/entertainment only. It is not medical or mental-health advice, diagnosis, or treatment."
}
```

**Response** (Error):
```json
{
  "error": "Dream not found."
}
```

**Example (Dart)**:
```dart
final analysis = await DreamService.analyseDream(dreamId);
print(analysis['analysis']);
```

**Analysis Format**:

The Gemini model returns analysis in this structure:

1. **Emotional Tone** (1-2 sentences)
2. **Key Symbols or Themes** (bullet points)
3. **Possible Real-Life Triggers** (bullet points)
4. **Journaling Questions** (3-5 questions)
5. **Grounding Suggestion** (one practical suggestion)
6. **Disclaimer** ("Not medical advice")

## Flutter Service Layer

### DreamService

Static service class for calling Firebase functions from Flutter.

**Location**: `lib/services/dream_service.dart`

#### Search

```dart
static Future<List<SearchResult>> search(String query, {int topK = 20})
```

Returns list of `SearchResult` objects with `dreamId`, `score`, and `snippet`.

#### CRUD Operations

```dart
static Future<Map<String, dynamic>> addDream(String text)
static Future<Map<String, dynamic>> updateDream(String dreamId, String text)
static Future<Map<String, dynamic>> deleteDream(String dreamId)
static Future<Map<String, dynamic>> getDream(String dreamId)
static Future<Map<String, dynamic>> listDreams({int limit = 20, int offset = 0})
```

#### AI Analysis

```dart
static Future<Map<String, dynamic>> analyseDream(String dreamId)
```

### Models

#### SearchResult

```dart
class SearchResult {
  final String dreamId;
  final double score;
  final String snippet;
  
  SearchResult({
    required this.dreamId,
    required this.score,
    required this.snippet,
  });
  
  factory SearchResult.fromMap(Map<String, dynamic> map);
  Map<String, dynamic> toMap();
}
```

## Error Handling

All functions return errors in this format:

```json
{
  "error": "Error message describing what went wrong"
}
```

Common error codes:

| Error Message | Cause | Solution |
|---------------|-------|----------|
| `Query parameter is required...` | Empty query | Provide non-empty query |
| `top_k must be between 1 and 100` | Invalid top_k | Use value 1-100 |
| `Dream not found` | Invalid dream_id | Check dream exists |
| `Text parameter is required...` | Empty text | Provide non-empty text |
| `limit must be between 1 and 100` | Invalid limit | Use value 1-100 |
| `offset must be non-negative` | Negative offset | Use value ≥ 0 |
| `Gemini returned empty response` | AI error | Retry request |

### Handling Errors in Dart

```dart
final result = await DreamService.search(query);
if (result.isEmpty) {
  // Show error to user
  print('No results found');
} else {
  // Process results
  for (var hit in results) {
    print(hit.snippet);
  }
}
```

For CRUD operations:

```dart
final result = await DreamService.addDream(text);
if (result.containsKey('error')) {
  // Handle error
  showDialog(
    context: context,
    builder: (context) => AlertDialog(
      title: Text('Error'),
      content: Text(result['error']),
    ),
  );
} else {
  // Success
  print('Dream added: ${result['dream_id']}');
}
```

## Rate Limits

Firebase Functions have the following limits:

| Resource | Limit |
|----------|-------|
| Concurrent requests | 1,000 per function |
| Timeout | 30 seconds |
| Max instances | 10 (configurable) |
| Memory | 256-512 MB per function |
| Cold start | 2-5 seconds (cached: <5ms) |

**Best Practices**:

1. Cache search results on client side
2. Debounce search queries (500ms)
3. Implement retry logic with exponential backoff
4. Use pagination for large result sets
5. Show loading states during function calls

## Database Schema

For reference, the PostgreSQL schema:

```sql
CREATE TABLE dreamscape (
    dream_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    text TEXT NOT NULL,
    text_tokens TSVECTOR,  -- Auto-populated by trigger
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- GIN index for fast full-text search
CREATE INDEX idx_dreamscape_text_tokens ON dreamscape USING GIN(text_tokens);

-- Trigger to auto-update text_tokens
CREATE TRIGGER dreamscape_text_tokens_trigger
BEFORE INSERT OR UPDATE ON dreamscape
FOR EACH ROW EXECUTE FUNCTION update_text_tokens();
```

## Security

### Current Setup

- Functions use Firebase Admin SDK
- Database credentials stored as Firebase secrets
- Cloud SQL Connector handles authentication
- No client-side API keys required

### Future Enhancements

1. Add Firebase Authentication
2. Implement user-specific dream storage
3. Add rate limiting per user
4. Add input sanitization
5. Add request validation middleware

## Performance

### Search Performance

- **Cold start**: ~2-5 seconds (first request)
- **Warm request**: <100ms (cached connection)
- **Index lookup**: O(log n) with GIN index
- **Result limit**: Max 100 per request

### Optimization Tips

1. **Client-side caching**: Cache recent searches
2. **Debouncing**: Wait 500ms before searching
3. **Pagination**: Use offset/limit for large datasets
4. **Connection pooling**: Automatic in db_utils.py
5. **Result limiting**: Request only what you need

## Examples

### Complete Search Flow

```dart
// 1. User enters query
final query = searchController.text;

// 2. Debounce (optional)
await Future.delayed(Duration(milliseconds: 500));

// 3. Search
setState(() => isLoading = true);
try {
  final results = await DreamService.search(query, topK: 20);
  
  // 4. Display results
  setState(() {
    searchResults = results;
    isLoading = false;
  });
} catch (e) {
  // 5. Handle error
  setState(() {
    error = e.toString();
    isLoading = false;
  });
}
```

### Complete CRUD Flow

```dart
// Add dream
final addResult = await DreamService.addDream(dreamText);
if (!addResult.containsKey('error')) {
  final dreamId = addResult['dream_id'];
  
  // Get dream
  final dream = await DreamService.getDream(dreamId);
  print(dream['text']);
  
  // Update dream
  await DreamService.updateDream(dreamId, "Updated text");
  
  // Delete dream
  await DreamService.deleteDream(dreamId);
}
```

### Complete Analysis Flow

```dart
// 1. Get dream
final dream = await DreamService.getDream(dreamId);

// 2. Show loading
showDialog(
  context: context,
  builder: (context) => Center(child: CircularProgressIndicator()),
);

// 3. Analyze
final analysis = await DreamService.analyseDream(dreamId);

// 4. Close loading
Navigator.pop(context);

// 5. Show analysis
if (!analysis.containsKey('error')) {
  showDialog(
    context: context,
    builder: (context) => AlertDialog(
      title: Text('Dream Analysis'),
      content: SingleChildScrollView(
        child: Text(analysis['analysis']),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: Text('Close'),
        ),
      ],
    ),
  );
}
```

## Version History

See [CHANGELOG.md](CHANGELOG.md) for version history and API changes.
