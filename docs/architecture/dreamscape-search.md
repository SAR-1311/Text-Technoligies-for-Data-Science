# Dreamscape Search Architecture

## Overview

Dreamscape supports four search modes, all accessed through a single `search` callable function with a `mode` parameter.

## Search Modes

### indexed (default)
- Uses PostgreSQL `tsvector` with GIN index
- Uses `ts_rank()` scoring for lexical relevance
- Applies length bounds + NSFW filters before ranking
- Returns `{ dream_id, score, snippet, nsfw }`

### full_scan
- Two-pass BM25 scoring over filtered rows
- Pass 1: compute document frequencies and average document length
- Pass 2: score each document and keep a top-k heap
- Batched reads via `fetchmany()` to control memory
- Returns `{ dream_id, score, snippet, nsfw }`

### vector
- Embeds query via Gemini embeddings
- Uses pgvector cosine distance (`<=>`)
- Converts similarity into the normalized `score` output field
- Applies identical length + NSFW filters used by lexical modes
- Returns `{ dream_id, similarity, score, snippet, nsfw }`

### hybrid
- Combines lexical (`indexed`) and semantic (`vector`) candidates
- Uses `alpha` weighting: `score = alpha * lex_norm + (1 - alpha) * sim`
- Uses `lex_k` and `vec_k` candidate pool sizes
- Returns `score` and `hybrid_score` for visibility/debugging
- Carries forward `nsfw` metadata from merged candidate pools

## Shared Filtering Layer

All modes share the same pre-ranking filters:
- `length_min_chars` (default `0`)
- `length_max_chars` (default omitted = no upper bound)
- `nsfw_filter` (`all`, `sfw_only`, `nsfw_only`)

Backward compatibility:
- Legacy `length_thresh` is still accepted and mapped to `length_min_chars` when `length_min_chars` is missing.

## Pipeline

```text
query -> tokenise -> mode dispatch
  indexed:   tsquery -> filtered index scan -> ts_rank -> paginate(batch_size, offset)
  full_scan: filtered rows -> BM25 passes -> heap -> paginate(batch_size, offset)
  vector:    embed(query) -> filtered pgvector lookup -> paginate(batch_size, offset)
  hybrid:    indexed(lex_k) + vector(vec_k) -> normalize -> blend(alpha) -> paginate(batch_size, offset)
```

## Deep-Link Routing

The Flutter web app now supports path-based deep links for dreams:
- `/` -> `DreamscapeHome` (search shell)
- `/dream/<dream_id>` -> standalone `DreamDetailPage`

Implementation details:
- `main.dart` uses `PathUrlStrategy` for non-hash URLs.
- Firebase Hosting uses SPA rewrites (`** -> /index.html`) so hard refresh and direct navigation keep working.

## Key Files

| File | Role |
|------|------|
| `functions/core/search.py` | Search params parsing, filter SQL, all mode implementations |
| `functions/main.py` | `search`, `search_http`, `find_related_dreams`, `get_dream` endpoints |
| `lib/models/dream_search_params.dart` | Flutter-side search parameter model + request serialization |
| `lib/models/search_result.dart` | Search result parsing (`score` fallback + `nsfw`) |
| `lib/pages/dreamscape_search.dart` | Search UI, advanced settings, loading overlay, dream routing |
| `lib/pages/dream_graph_page.dart` | Graph neighbors UI with full-text + NSFW node metadata |
| `lib/pages/dream_detail_page.dart` | Standalone dream detail destination for links and in-app opens |
| `firebase.json` | SPA rewrite for deep-link routing |

## SearchParams Contract

```python
SearchParams(
    query: str,
    table: str = "dreamscape",
    batch_size: int = 20,
    offset: int = 0,
    mode: str = "indexed",
    drop_stopwords: bool = True,
    bm25_k1: float = 1.5,
    bm25_b: float = 0.75,
    bm25_batch_size: int = 1000,
    alpha: float = 0.8,
    lex_k: int = 50,
    vec_k: int = 50,
    length_min_chars: int = 0,
    length_max_chars: int | None = None,
    nsfw_filter: str = "all",
    enable_seqscan: bool = True,
)
```

Backward compatibility:
- `top_k` is still accepted in requests and mapped to `batch_size`.
