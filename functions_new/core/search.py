import heapq
import itertools
import math
import re
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple, Any

from db_utils import db_cursor

_hit_counter = itertools.count()

# ---------------------------------------------------------------------
# Tokenising + BM25
# ---------------------------------------------------------------------

# Basic English stopword set used by the default tokeniser
_DEFAULT_STOPWORDS = {
    "the", "a", "an", "in", "on", "and", "or", "of", "to", "for", "with", "at",
    "by", "from", "is", "are", "was", "were", "be", "been", "it", "this", "that",
    "as", "but", "if", "then", "than", "so", "not", "no", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "them", "us", "my", "your", "our",
}


def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """
    Lowercase, alphanumeric tokeniser. Keeps only [a-z0-9]+ tokens and
    optionally removes a small English stopword set.
    """
    if not text:
        return []

    # Extract lowercase alphanumeric tokens
    tokens = re.findall(r"[a-z0-9]+", text.lower())

    # Optionally drop stopwords
    if drop_stopwords:
        tokens = [t for t in tokens if t not in _DEFAULT_STOPWORDS]

    return tokens


def _term_frequencies(tokens: Iterable[str], query_terms_set: set) -> Dict[str, int]:
    """
    Count term frequencies only for query terms (keeps things fast and memory-light).
    """
    tf: Dict[str, int] = {}

    # Count only tokens that appear in the query
    for token in tokens:
        if token in query_terms_set:
            tf[token] = tf.get(token, 0) + 1

    return tf


def _bm25_idf(n_docs: int, df: int) -> float:
    """
    BM25+ style IDF (non-negative): log(1 + (N - df + 0.5)/(df + 0.5)).
    """
    return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))


def _bm25_term_score(
    tf: int,
    doc_len: int,
    avgdl: float,
    idf: float,
    k1: float,
    b: float,
) -> float:
    """
    Compute the BM25 contribution of a single term for a single document.
    """
    if tf <= 0:
        return 0.0

    # Guard against degenerate average document length
    if avgdl <= 0.0:
        avgdl = 1.0

    denom = tf + k1 * (1.0 - b + b * (doc_len / avgdl))

    return idf * (tf * (k1 + 1.0)) / denom


@dataclass(frozen=True)
class SearchHit:
    dream_id: str
    score: float
    snippet: str


def _fetch_rows_in_batches(cur, sql: str, batch_size: int) -> Iterable[Tuple[str, str]]:
    """
    Stream (dream_id, text) rows from a cursor in fixed-size batches.
    """
    # Execute the base query once
    cur.execute(sql)

    # Yield rows batch by batch to keep memory usage bounded
    while True:
        batch = cur.fetchmany(batch_size)
        if not batch:
            break

        for dream_id, text in batch:
            yield str(dream_id), (text or "")


def bm25_search_indexed(
    *,
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
    k1: float = 1.5,
    b: float = 0.75,
    drop_stopwords: bool = True,
) -> Dict[str, Any]:
    """
    Index-optimised BM25 search using PostgreSQL full-text index.

    - Uses text_tokens tsvector index if present.
    - Ranks candidates using ts_rank.
    - Returns a small result payload suitable for direct JSON serialisation.
    """
    # Tokenise the query
    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "method": "indexed_tsvector",
            "results": [],
        }

    # Build PostgreSQL tsquery from tokens
    ts_query = " & ".join(query_tokens)

    with db_cursor() as cur:
        # Use indexed search with ts_rank scoring
        cur.execute(
            f"""
            SELECT 
                dream_id,
                text,
                ts_rank(text_tokens, to_tsquery('english', %s)) AS score
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s)
            ORDER BY score DESC
            LIMIT %s;
            """,
            (ts_query, ts_query, top_k),
        )

        # Build SearchHit objects for all returned rows
        hits: List[SearchHit] = []
        for dream_id, text, score in cur.fetchall():
            text_value = text or ""

            snippet = (
                text_value[:200] + "…"
                if len(text_value) > 200
                else text_value
            )

            hits.append(
                SearchHit(
                    dream_id=str(dream_id),
                    score=float(score),
                    snippet=snippet,
                )
            )

    return {
        "query": query,
        "query_tokens": query_tokens,
        "method": "indexed_tsvector",
        "results": [hit.__dict__ for hit in hits],
    }


def bm25_search_full_scan(
    *,
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
    batch_size: int = 1000,
    k1: float = 1.5,
    b: float = 0.75,
    drop_stopwords: bool = True,
) -> Dict[str, Any]:
    """
    Full-table BM25 scan.

    - No indices required.
    - Two passes: first computes N / avgdl / df(query terms),
      second computes scores and keeps a top_k heap.
    """
    # Tokenise the query
    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "stats": {},
            "results": [],
        }

    # Compute query term frequencies (for repeated words)
    query_term_frequencies: Dict[str, int] = {}
    for token in query_tokens:
        query_term_frequencies[token] = query_term_frequencies.get(token, 0) + 1

    query_terms = list(query_term_frequencies.keys())
    query_terms_set = set(query_terms)

    sql = f"SELECT dream_id, text FROM {table};"

    # ------------------------------------------------------------------
    # PASS 1: compute df for query terms and average document length
    # ------------------------------------------------------------------
    document_frequencies: Dict[str, int] = {term: 0 for term in query_terms}
    n_docs = 0
    total_len = 0

    with db_cursor() as cur:
        for _dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)

            # Track total length and document count
            doc_len = len(tokens)
            total_len += doc_len
            n_docs += 1

            # Compute tf for this document and detect presence of query terms
            tf = _term_frequencies(tokens, query_terms_set)
            for term in query_terms:
                if tf.get(term, 0) > 0:
                    document_frequencies[term] += 1

    avgdl = (total_len / n_docs) if n_docs > 0 else 0.0

    # Pre-compute IDF for each query term
    idf: Dict[str, float] = {
        term: _bm25_idf(n_docs, document_frequencies[term]) for term in query_terms
    }

    # ------------------------------------------------------------------
    # PASS 2: compute scores and maintain a fixed-size top_k heap
    # ------------------------------------------------------------------
    heap: List[Tuple[float, int, SearchHit]] = []

    with db_cursor() as cur:
        for dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)

            # Compute term frequencies for this document
            tf = _term_frequencies(tokens, query_terms_set)

            # Aggregate BM25 score for this document
            score = 0.0
            for term in query_terms:
                term_score = _bm25_term_score(
                    tf=tf.get(term, 0),
                    doc_len=doc_len,
                    avgdl=avgdl,
                    idf=idf[term],
                    k1=k1,
                    b=b,
                )
                score += term_score * float(query_term_frequencies.get(term, 1))

            # Skip documents with zero score
            if score <= 0.0:
                continue

            text_value = text or ""
            snippet = (
                text_value[:200] + "…"
                if len(text_value) > 200
                else text_value
            )

            hit = SearchHit(
                dream_id=dream_id,
                score=score,
                snippet=snippet,
            )

            # Maintain a min-heap of the top_k hits
            if len(heap) < top_k:
                heapq.heappush(heap, (score, next(_hit_counter), hit))
            else:
                if score > heap[0][0]:
                    heapq.heapreplace(heap, (score, next(_hit_counter), hit))

    # Sort the heap into descending score order
    hits: List[SearchHit] = [
        entry[2] for entry in sorted(heap, key=lambda entry: entry[0], reverse=True)
    ]

    return {
        "query": query,
        "query_tokens": query_tokens,
        "stats": {
            "n_docs": n_docs,
            "avgdl": avgdl,
            "df": document_frequencies,
            "idf": idf,
            "k1": k1,
            "b": b,
            "drop_stopwords": drop_stopwords,
        },
        "results": [hit.__dict__ for hit in hits],
    }


def vector_search(
    conn,
    query_vec_str: str,
    top_k: int = 20,
    table: str = "dreamscape",
) -> List[Dict[str, Any]]:
    """
    Vector similarity search using pgvector.

    Returns a list of small dicts, ready to be merged into a hybrid search
    representation.
    """
    with conn.cursor() as cur:
        # Query top_k most similar embeddings
        sql = f"""
        SELECT dream_id,
               content,
               1 - (embedding <=> %s) AS similarity
        FROM {table}
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> %s
        LIMIT %s;
        """
        cur.execute(sql, (query_vec_str, query_vec_str, top_k))

        results: List[Dict[str, Any]] = []

        for dream_id, content, similarity in cur.fetchall():
            content_value = content or ""
            snippet = (
                content_value[:200] + "…"
                if len(content_value) > 200
                else content_value
            )

            results.append(
                {
                    "dream_id": str(dream_id),
                    "similarity": float(similarity),
                    "snippet": snippet,
                }
            )

    return results


def hybrid_search(
    conn,
    query: str,
    top_k: int = 20,
    table: str = "dreamscape",
    lex_k: int = 50,
    vec_k: int = 50,
    alpha: float = 0.5,
) -> Dict[str, Any]:
    """
    Hybrid lexical + vector search.

    - Runs BM25 over a pre-tokenised tsvector column.
    - Runs vector similarity search over pgvector embeddings.
    - Normalises lexical scores and blends with vector similarity with weight alpha.
    """
    # Run lexical (BM25) search for a broader candidate set
    lexical_result = bm25_search_indexed(
        query=query,
        table=table,
        top_k=lex_k,
    )
    lexical_hits = lexical_result.get("results", [])

    # Guard against completely empty lexical results
    if not lexical_hits:
        lexical_hits = []

    # Embed the query and convert to pgvector representation
    # NOTE: embed(...) and pgvector(...) must be defined by the caller.
    query_vector = embed(query)               # type: ignore[name-defined]
    query_vector_str = pgvector(query_vector) # type: ignore[name-defined]

    # Run vector search
    vector_hits = vector_search(
        conn=conn,
        query_vec_str=query_vector_str,
        top_k=vec_k,
        table=table,
    )

    # ------------------------------------------------------------------
    # Normalise lexical scores and seed merged result map
    # ------------------------------------------------------------------
    merged: Dict[str, Dict[str, Any]] = {}

    max_lex_score = max(
        (float(hit.get("score", 0.0)) for hit in lexical_hits),
        default=1.0,
    ) or 1.0

    for hit in lexical_hits:
        dream_id = hit["dream_id"]
        raw_score = float(hit.get("score", 0.0))
        snippet = hit.get("snippet", "")

        # Normalise lexical score into [0, 1] and apply lexical weight
        normalised_lex_score = (raw_score / max_lex_score) * alpha

        merged[dream_id] = {
            "dream_id": dream_id,
            "score": normalised_lex_score,
            "snippet": snippet,
            "lex_score": raw_score,
            "semantic_similarity": None,
        }

    # ------------------------------------------------------------------
    # Blend in vector scores
    # ------------------------------------------------------------------
    for hit in vector_hits:
        dream_id = hit["dream_id"]
        similarity = float(hit.get("similarity", 0.0))

        # Clamp similarity into [0, 1] before blending
        similarity_01 = max(0.0, min(1.0, similarity))

        if dream_id not in merged:
            # Seed new entry for purely vector-based hit
            merged[dream_id] = {
                "dream_id": dream_id,
                "score": 0.0,
                "snippet": hit.get("snippet", ""),
                "lex_score": 0.0,
                "semantic_similarity": similarity,
            }
        else:
            # Attach semantic similarity and ensure snippet is populated
            merged[dream_id]["semantic_similarity"] = similarity
            if not merged[dream_id].get("snippet"):
                merged[dream_id]["snippet"] = hit.get("snippet", "")

        # Add vector contribution with weight (1 - alpha)
        merged[dream_id]["score"] += (1.0 - alpha) * similarity_01

    # Sort by blended score and truncate to the requested top_k
    results = sorted(
        merged.values(),
        key=lambda item: item["score"],
        reverse=True,
    )[:top_k]

    return {
        "query": query,
        "method": "hybrid",
        "results": results,
    }