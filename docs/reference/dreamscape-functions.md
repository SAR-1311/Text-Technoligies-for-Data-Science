# Dreamscape Firebase Function Contracts

All callable functions use `@https_fn.on_call(region="europe-west3")`.
HTTP endpoints use `@https_fn.on_request(region="europe-west3")`.

## Callable Functions (Flutter-facing)

### search
- **Input**: `{ query, top_k?, mode?, k1?, b?, batch_size?, drop_stopwords? }`
- **Modes**: `indexed` (default), `full_scan`, `vector`, `hybrid`
- **Output**: `{ query, query_tokens?, method, results: [{ dream_id, score, snippet }] }`
- **Error**: `{ error: "..." }`

### add_dream
- **Input**: `{ text, title? }`
- **Output**: `{ success: true, dream_id, message }`
- **Secrets**: DB + Gemini (for embedding)

### get_dream
- **Input**: `{ dream_id }`
- **Output**: `{ dream_id, title, text }`

### update_dream
- **Input**: `{ dream_id, text }`
- **Output**: `{ success: true, dream_id, message }`
- **Secrets**: DB + Gemini (re-embeds on update)

### delete_dream
- **Input**: `{ dream_id }`
- **Output**: `{ success: true, dream_id, message }`

### list_dreams
- **Input**: `{ limit? (1-100, default 20), offset? (default 0) }`
- **Output**: `{ dreams: [{ dream_id, title, text, snippet }], total, limit, offset }`

### random_dream
- **Input**: `{}`
- **Output**: `{ dream_id, title, text, snippet }`

### analyse_dream
- **Input**: `{ dream_id }` (also accepts `id` key)
- **Output**: `{ dream_id, analysis, disclaimer }`
- **Secrets**: DB + Gemini

### get_dream_count
- **Input**: `{}`
- **Output**: `{ count }`
- **Note**: Uses Firestore cache with 60-second TTL

## HTTP Endpoints (testing and external access)

### search_http
- **URL**: `GET /search_http?query=...&mode=indexed&top_k=20`
- **Returns**: Same structure as search callable

### get_dream_count_http
- **URL**: `GET /get_dream_count_http`
- **Returns**: Diagnostic text with count and cache info

### get_newest_dreams_http
- **URL**: `GET /get_newest_dreams_http`
- **Action**: Fetches dreams from Reddit via PushShift, embeds, inserts to DB
- **Returns**: Diagnostic text with timing info

## Scheduled Functions

### get_newest_dreams
- **Schedule**: Every 3 minutes
- **Action**: Same as get_newest_dreams_http but automated

## Secret Groups

| Group | Secrets |
|-------|---------|
| DB | INSTANCE_CONNECTION_NAME, DB_USER, DB_PASS, DB_NAME |
| Gemini | GEMINI_API_KEY |
| All | DB + Gemini |

## Database Schema (dreamscape table)

| Column | Type | Notes |
|--------|------|-------|
| dream_id | UUID | Primary key, gen_random_uuid() |
| title | TEXT | Default '' |
| body | TEXT | Default '' |
| content | TEXT | NOT NULL, title + body combined |
| author | TEXT | Default '' |
| score | INTEGER | Reddit upvotes, default 0 |
| created_at | TIMESTAMP | Default CURRENT_TIMESTAMP |
| nsfw | BOOLEAN | Default FALSE |
| embedding | VECTOR(768) | Gemini embedding-001, L2 normalised |
| content_length | INTEGER | Auto-computed by trigger |
| metadata | JSONB | subreddit, url, num_comments |
| text_tokens | TSVECTOR | Auto-computed by trigger |
| updated_at | TIMESTAMP | Auto-updated by trigger |
