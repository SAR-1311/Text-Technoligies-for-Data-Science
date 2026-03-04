# Dreamscape Search Architecture

## Overview

Dreamscape supports four search modes, all accessed through a single `search` callable function with a `mode` parameter.

## Search Modes

### indexed (default)
- Uses PostgreSQL `tsvector` with GIN index
- Uses `ts_rank()` scoring for lexical relevance
- Applies length bounds + NSFW filters before ranking

### full_scan
- Two-pass BM25 scoring over filtered rows
- Pass 1: compute document frequencies and average document length
- Pass 2: score each document and keep a top-k heap
- Batched reads via `fetchmany()` to control memory

### vector
- Embeds query via Gemini embeddings
- Uses pgvector cosine distance (`<=>`)
- Converts similarity into the normalized `score` output field
- Applies identical length + NSFW filters used by lexical modes

### hybrid
- Combines lexical (`indexed`) and semantic (`vector`) candidates
- Uses `alpha` weighting: `score = alpha * lex_norm + (1 - alpha) * sim`
- Uses `lex_k` and `vec_k` candidate pool sizes
- Returns `score` and `hybrid_score` for visibility/debugging

## Shared Filtering Layer

All modes share the same pre-ranking filters:
- `length_min_chars` (default `0`)
- `length_max_chars` (default omitted = no upper bound)
- `nsfw_filter` (`all`, `sfw_only`, `nsfw_only`)

Backward compatibility:
- legacy `length_thresh` is still accepted and mapped to `length_min_chars` when `length_min_chars` is missing.

## Pipeline

```text
query -> tokenise -> mode dispatch
  indexed:   tsquery -> filtered index scan -> ts_rank -> top_k
  full_scan: filtered rows -> BM25 passes -> heap -> top_k
  vector:    embed(query) -> filtered pgvector lookup -> top_k
  hybrid:    indexed(lex_k) + vector(vec_k) -> normalize -> blend(alpha) -> top_k
```

## Key Files

| File | Role |
|------|------|
| `functions/core/search.py` | Search params parsing, filter SQL, all mode implementations |
| `functions/main.py` | `search`, `search_http`, `find_related_dreams`, `get_dream` endpoints |
| `lib/models/dream_search_params.dart` | Flutter-side search parameter model + request serialization |
| `lib/pages/dreamscape_search.dart` | Search UI, advanced settings, loading overlay |
| `lib/pages/dream_graph_page.dart` | Graph neighbors UI with full-text node payload support |

## SearchParams Contract

```python
SearchParams(
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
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
