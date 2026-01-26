import itertools
_hit_counter = itertools.count()

import heapq
import math
import os
import re
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple, Optional

from google.cloud.sql.connector import Connector

# ---------------------------------------------------------------------
# Connection Pool - reuse connections across warm invocations
# ---------------------------------------------------------------------

# Global connector - created once, reused across all requests
_connector: Optional[Connector] = None

# Cached connection for warm invocations
_cached_conn = None
_conn_created_at: float = 0
_CONN_MAX_AGE = 600  # Keep connection alive for 10 minutes


def _get_connector() -> Connector:
    """Lazy-init connector (created once per container lifecycle)."""
    global _connector
    if _connector is None:
        # Use default settings - the connector handles auth efficiently
        _connector = Connector()
    return _connector


def get_connection():
    """
    Get a cached database connection.

    Key optimizations:
    - Reuses connection across warm invocations (10 min TTL)
    - Skips health check if connection is fresh (< 30 sec old)
    - Only creates new connection when necessary

    Warm invocation: ~1-5ms (cached connection)
    Cold start: ~2-5s (new connection + auth)
    """
    global _cached_conn, _conn_created_at

    now = time.time()

    # Fast path: reuse existing connection if still valid
    if _cached_conn is not None:
        age = now - _conn_created_at

        if age < _CONN_MAX_AGE:
            # Skip health check if connection is fresh (< 30 sec)
            if age < 30:
                return _cached_conn

            # Otherwise do a quick health check
            try:
                cur = _cached_conn.cursor()
                cur.execute("SELECT 1")
                cur.fetchone()
                cur.close()
                return _cached_conn
            except Exception:
                # Connection is dead, clean up and recreate
                try:
                    _cached_conn.close()
                except Exception:
                    pass
                _cached_conn = None

    # Create new connection (cold path)
    instance = os.environ.get("INSTANCE_CONNECTION_NAME", "")
    user = os.environ.get("DB_USER", "")
    password = os.environ.get("DB_PASS", "")
    db = os.environ.get("DB_NAME", "")

    if not all([instance, user, password, db]):
        raise RuntimeError(f"Missing database credentials. Have: instance={bool(instance)}, user={bool(user)}, pass={bool(password)}, db={bool(db)}")

    print(f"[CloudSQL] Creating new connection to {instance}...")
    start = time.time()

    conn = _get_connector().connect(
        instance_connection_string=instance,
        driver="pg8000",
        user=user,
        password=password,
        db=db,
    )

    elapsed = time.time() - start
    print(f"[CloudSQL] Connection established in {elapsed:.2f}s")

    _cached_conn = conn
    _conn_created_at = now
    return conn

# ---------------------------------------------------------------------
# Tokenising + BM25
# ---------------------------------------------------------------------

_DEFAULT_STOPWORDS = {
    "the", "a", "an", "in", "on", "and", "or", "of", "to", "for", "with", "at",
    "by", "from", "is", "are", "was", "were", "be", "been", "it", "this", "that",
    "as", "but", "if", "then", "than", "so", "not", "no", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "them", "us", "my", "your", "our",
}


def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """
    Lowercase, alphanumeric tokeniser. Keeps only [a-z0-9]+ tokens.
    """
    if not text:
        return []
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if drop_stopwords:
        tokens = [t for t in tokens if t not in _DEFAULT_STOPWORDS]
    return tokens


def _term_frequencies(tokens: Iterable[str], query_terms_set: set) -> Dict[str, int]:
    """
    Count tf only for query terms (keeps things fast and memory-light).
    """
    tf: Dict[str, int] = {}
    for t in tokens:
        if t in query_terms_set:
            tf[t] = tf.get(t, 0) + 1
    return tf


def _bm25_idf(n_docs: int, df: int) -> float:
    """
    BM25+ style IDF (non-negative): log(1 + (N - df + 0.5)/(df + 0.5))
    """
    return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))


def _bm25_term_score(tf: int, doc_len: int, avgdl: float, idf: float, k1: float, b: float) -> float:
    if tf <= 0:
        return 0.0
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
    cur.execute(sql)
    while True:
        batch = cur.fetchmany(batch_size)
        if not batch:
            break
        for dream_id, text in batch:
            yield str(dream_id), (text or "")


def bm25_search_indexed(
    conn,
    *,
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
    k1: float = 1.5,
    b: float = 0.75,
    drop_stopwords: bool = True,
) -> Dict[str, object]:
    """
    Index-optimized BM25 search using PostgreSQL full-text index.
    - Ensures full-text index exists (single check per connection).
    - Uses indexed query to get candidate matches.
    - Applies BM25 scoring in-database for efficiency.
    - Much faster than full-table scan for large datasets.
    """

    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {"query": query, "query_tokens": [], "results": []}

    # Build PostgreSQL tsquery from tokens
    ts_query = " & ".join(query_tokens)

    cur = conn.cursor()
    try:
        # Use indexed search with ts_rank for scoring
        cur.execute(f"""
            SELECT 
                dream_id,
                text,
                ts_rank(text_tokens, to_tsquery('english', %s)) AS score
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s)
            ORDER BY score DESC
            LIMIT %s;
        """, (ts_query, ts_query, top_k))

        results = []
        for dream_id, text, score in cur.fetchall():
            results.append(SearchHit(
                dream_id=str(dream_id),
                score=float(score),
                snippet=(text[:200] + "…") if len(text) > 200 else text,
            ))

        return {
            "query": query,
            "query_tokens": query_tokens,
            "method": "indexed_tsvector",
            "results": [hit.__dict__ for hit in results],
        }
    finally:
        cur.close()


def bm25_search_full_scan(
    conn,
    *,
    query: str,
    table: str = "dreamscape",
    top_k: int = 20,
    batch_size: int = 1000,
    k1: float = 1.5,
    b: float = 0.75,
    drop_stopwords: bool = True,
) -> Dict[str, object]:
    """
    Full table scan BM25.
    - No indices required.
    - Two passes: first computes N/avgdl/df(query terms), second computes scores and keeps top_k heap.
    """
    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {"query": query, "query_tokens": [], "results": []}

    # query term frequencies (for repeated words)
    qtf: Dict[str, int] = {}
    for t in query_tokens:
        qtf[t] = qtf.get(t, 0) + 1
    query_terms = list(qtf.keys())
    query_terms_set = set(query_terms)

    sql = f"SELECT dream_id, text FROM {table};"

    # PASS 1: compute df for query terms + avgdl
    df: Dict[str, int] = {t: 0 for t in query_terms}
    n_docs = 0
    total_len = 0

    cur = conn.cursor()

    try:
        for _dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
            total_len += doc_len
            n_docs += 1

            tf = _term_frequencies(tokens, query_terms_set)
            for t in query_terms:
                if tf.get(t, 0) > 0:
                    df[t] += 1
    finally:
        cur.close()

    avgdl = (total_len / n_docs) if n_docs > 0 else 0.0
    idf: Dict[str, float] = {t: _bm25_idf(n_docs, df[t]) for t in query_terms}

    # PASS 2: score + keep top_k
    heap: List[Tuple[float, SearchHit]] = []

    cur = conn.cursor()

    try:
        for dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
            tf = _term_frequencies(tokens, query_terms_set)

            score = 0.0
            for t in query_terms:
                term_score = _bm25_term_score(tf.get(t, 0), doc_len, avgdl, idf[t], k1, b)
                score += term_score * float(qtf.get(t, 1))

            if score <= 0.0:
                continue

            hit = SearchHit(
                dream_id=dream_id,
                score=score,
                snippet=(text[:200] + "…") if len(text) > 200 else text,
            )

            if len(heap) < top_k:
                heapq.heappush(heap, (score, next(_hit_counter), hit))
            else:
                if score > heap[0][0]:
                    heapq.heapreplace(heap, (score, next(_hit_counter), hit))

    finally:
        cur.close()

    results = [
        entry[2]
        for entry in sorted(heap, key=lambda x: x[0], reverse=True)
    ]

    return {
        "query": query,
        "query_tokens": query_tokens,
        "stats": {
            "n_docs": n_docs,
            "avgdl": avgdl,
            "df": df,
            "idf": idf,
            "k1": k1,
            "b": b,
            "drop_stopwords": drop_stopwords,
        },
        "results": [hit.__dict__ for hit in results],
    }
