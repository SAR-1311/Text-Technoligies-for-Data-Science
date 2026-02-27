import itertools
_hit_counter = itertools.count()

import heapq
import math
import os
import re
import time
from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple, Optional
from db_utils import db_cursor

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

    with db_cursor() as cur:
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


def bm25_search_full_scan(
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

    with db_cursor() as cur:
        for _dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
            total_len += doc_len
            n_docs += 1

            tf = _term_frequencies(tokens, query_terms_set)
            for t in query_terms:
                if tf.get(t, 0) > 0:
                    df[t] += 1

    avgdl = (total_len / n_docs) if n_docs > 0 else 0.0
    idf: Dict[str, float] = {t: _bm25_idf(n_docs, df[t]) for t in query_terms}

    # PASS 2: score + keep top_k
    heap: List[Tuple[float, SearchHit]] = []

    with db_cursor() as cur:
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


def vector_search(conn, query_vec_str, top_k=20):
    with conn.cursor() as cur:
        sql = """
        SELECT dream_id, content,
               1 - (embedding <=> %s) AS similarity
        FROM dreamscape
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> %s
        LIMIT %s;
        """
        cur.execute(sql, (query_vec_str, query_vec_str, top_k))
        out = []
        for row in cur.fetchall():
            dream_id = str(row[0])
            content = row[1] or ""
            sim = float(row[2])

            out.append({
                "dream_id": dream_id,
                "similarity": sim,
                "snippet": content[:200] + ("…" if len(content) > 200 else "")
            })
        return out



def hybrid_search(conn, query, top_k=20):
    lex_k = 50
    vec_k = 50
    alpha = 0.5 #equally weight them i guess
    #buh25
    lex = bm25_search_indexed(
        conn,
        query=query,
        table="dreamscape",
        top_k=lex_k,
    ).get("results", [])

    #vectuh
    qvec = embed(query) #need to make embed function
    qvec_str = pgvector(qvec) #function that converts vector to postgres vector 
    vec = vector_search(conn, qvec_str, top_k=vec_k)

    merged = {}
    max_lex = max([r.get("score", 0.0) for r in lex], default=1.0) or 1.0
    for r in lex:
        id = r["dream_id"]
        merged[id] = {
            "dream_id": id,
            "score": (float(r.get("score", 0.0)) / max_lex) * alpha,
            "snippet": r.get("snippet", ""),
            "lex_score": float(r.get("score", 0.0)),
            "semantic_similarity": None,
        }
    for r in vec:
        id = r["dream_id"]
        sim = float(r.get("similarity", 0.0))
        sim01 = max(0.0, min(1.0, sim))

        if id not in merged:
            merged[id] = {
                "dream_id": id,
                "score": 0.0,
                "snippet": r.get("snippet", ""),
                "lex_score": 0.0,
                "semantic_similarity": sim,
            }
        else:
            merged[id]["semantic_similarity"] = sim
            if not merged[id].get("snippet"):
                merged[id]["snippet"] = r.get("snippet", "")

        merged[id]["score"] += (1.0 - alpha) * sim01

    results = sorted(merged.values(), key=lambda x: x["score"], reverse=True)[:top_k]

    return {
        "query": query,
        "method": "hybrid",
        "results": results,
    }