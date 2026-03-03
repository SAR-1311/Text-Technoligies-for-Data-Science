# Dreamscape Search Architecture

## Overview

Dreamscape supports four search modes, all accessed through a single `search` callable function with a `mode` parameter.

## Search Modes

### indexed (default)
- Uses PostgreSQL `tsvector` with GIN index
- O(1) term lookups via `ts_rank()` scoring
- Trigger auto-updates `text_tokens` on INSERT/UPDATE
- Fastest mode, suitable for most queries

### full_scan
- Two-pass BM25 scoring over the entire table
- Pass 1: Compute document frequencies and average document length
- Pass 2: Score each document and maintain a top-k heap
- Batched reads via `fetchmany()` to control memory
- Configurable `k1`, `b`, and `batch_size` parameters

### vector
- Embeds query via Gemini `embedding-001` (768 dimensions)
- Uses pgvector `<=>` cosine distance operator
- IVFFlat index with 100 lists for approximate nearest neighbour
- All embeddings are L2-normalised before storage

### hybrid
- Combines `indexed` (lexical) and `vector` (semantic) results
- Fetches top 50 from each mode
- Normalises lexical scores to [0, 1]
- Blends with alpha=0.5: `score = alpha * lex_norm + (1-alpha) * sim`
- Deduplicates by dream_id, merges scores

## Pipeline

```
query -> tokenise -> [mode dispatch]
  indexed:   tsquery -> GIN lookup -> ts_rank -> top_k
  full_scan: tokenise all docs -> BM25 score -> heap -> top_k
  vector:    embed_txt(query) -> pgvector <=> -> top_k
  hybrid:    indexed(50) + vector(50) -> normalise -> blend -> top_k
```

## Key Files

| File | Role |
|------|------|
| `functions/core/search.py` | All search modes, SearchParams, tokeniser |
| `functions/core/llm.py` | embed_txt(), embed_dreams() |
| `functions/core/db_utils.py` | db_cursor() context manager |
| `functions/main.py` | search() and search_http() endpoints |

## SearchParams

```python
SearchParams(
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
    drop_stopwords: bool = True,
    bm25_k1: float = 1.5,
    bm25_b: float = 0.75,
    bm25_batch: int = 1000,
)
```
