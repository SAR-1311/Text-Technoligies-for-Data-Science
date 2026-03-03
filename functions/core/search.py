import heapq
import itertools
import math
import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Tuple

from .db_utils import db_cursor
from .llm import embed_txt


# The default English stopwords to filter from queries
_DEFAULT_STOPWORDS: set[str] = {
    "the", "a", "an", "in", "on", "and", "or", "of", "to", "for", "with", "at",
    "by", "from", "is", "are", "was", "were", "be", "been", "it", "this", "that",
    "as", "but", "if", "then", "than", "so", "not", "no", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "them", "us", "my", "your", "our",
}

# The max snippet length for search results
_SNIPPET_MAX_LENGTH = 200

# The global hit counter for heap tie-breaking
_hit_counter = itertools.count()


class SearchParams:

    def __init__(self,
        query: str,
        table: str = "dreamscape",
        top_k: int = 20,
        drop_stopwords: bool = True,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        bm25_batch: int = 1000,
    ):

        # Store the search parameters
        self.query = query
        self.table = table
        self.top_k = top_k
        self.drop_stopwords = drop_stopwords
        self.k1 = bm25_k1
        self.b = bm25_b
        self.batch_size = bm25_batch


def _build_snippet(text: str, max_length: int = _SNIPPET_MAX_LENGTH) -> str:

    if len(text) <= max_length:
        return text

    return text[:max_length] + "…"


def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:

    if not text:
        return []

    # Extract lowercase alphanumeric tokens
    tokens = re.findall(r"[a-z0-9]+", text.lower())

    # Remove stopwords if requested
    if drop_stopwords:
        tokens = [token for token in tokens if token not in _DEFAULT_STOPWORDS]

    return tokens


def _term_frequencies(tokens: Iterable[str], query_terms_set: set[str]) -> Dict[str, int]:

    tf: Dict[str, int] = {}

    # Count only query terms
    for token in tokens:
        if token in query_terms_set:
            tf[token] = tf.get(token, 0) + 1

    return tf


def _bm25_idf(n_docs: int, df: int) -> float:

    return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))


def _bm25_term_score(
    *,
    tf: int,
    doc_len: int,
    avgdl: float,
    idf: float,
    k1: float,
    b: float,
) -> float:

    if tf <= 0:
        return 0.0

    if avgdl <= 0.0:
        avgdl = 1.0

    denom = tf + k1 * (1.0 - b + b * (doc_len / avgdl))

    return idf * (tf * (k1 + 1.0)) / denom

def vec2pgvec(vec: list[float]) -> str:
    return str(vec)

def validateVectuh(p: SearchParams) -> SearchParams:
    if p.query_vec_str:
        return p
    p.query_vec_str = vec2pgvec(embed_txt(p.query))
    return p


@dataclass(frozen=True)
class SearchHit:
    dream_id: str
    score: float
    snippet: str


def _fetch_rows_in_batches(
    cur: Any,
    sql: str,
    batch_size: int,
) -> Iterable[Tuple[str, str]]:

    cur.execute(sql)

    while True:

        batch = cur.fetchmany(batch_size)
        if not batch:
            break

        for dream_id, content in batch:
            yield str(dream_id), (content or "")


# ---------------------------------------------------------------------
# BM25: indexed tsvector path
# ---------------------------------------------------------------------

def bm25_search_indexed(search_params: SearchParams) -> Dict[str, Any]:

    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    drop_stopwords = search_params.drop_stopwords

    # Tokenise the query
    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)

    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "method": "indexed_tsvector",
            "results": [],
        }

    # Build the tsquery string
    ts_query = " & ".join(query_tokens)

    # Run the indexed search
    with db_cursor() as cur:

        cur.execute(
            f"""
            SELECT
                dream_id,
                content,
                ts_rank(text_tokens, to_tsquery('english', %s)) AS score
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s)
            ORDER BY score DESC
            LIMIT %s;
            """,
            (ts_query, ts_query, top_k),
        )

        # Build the result hits
        hits: List[SearchHit] = []

        for dream_id, content, score in cur.fetchall():

            content_value = content or ""

            hits.append(
                SearchHit(
                    dream_id=str(dream_id),
                    score=float(score),
                    snippet=_build_snippet(content_value),
                )
            )

    return {
        "query": query,
        "query_tokens": query_tokens,
        "method": "indexed_tsvector",
        "results": [hit.__dict__ for hit in hits],
    }


# ---------------------------------------------------------------------
# BM25: full-table scan path
# ---------------------------------------------------------------------

def bm25_search_full_scan(search_params: SearchParams) -> Dict[str, Any]:

    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    batch_size = search_params.batch_size
    k1 = search_params.k1
    b = search_params.b
    drop_stopwords = search_params.drop_stopwords

    # Tokenise the query
    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)

    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "stats": {},
            "results": [],
        }

    # Count query term frequencies
    query_term_frequencies: Dict[str, int] = {}
    for token in query_tokens:
        query_term_frequencies[token] = query_term_frequencies.get(token, 0) + 1

    query_terms = list(query_term_frequencies.keys())
    query_terms_set = set(query_terms)

    sql = f"SELECT dream_id, content FROM {table};"

    # PASS 1: compute df for query terms and average document length
    document_frequencies: Dict[str, int] = {term: 0 for term in query_terms}
    n_docs = 0
    total_len = 0

    with db_cursor() as cur:

        for _dream_id, content in _fetch_rows_in_batches(cur, sql, batch_size):

            tokens = tokenise(content, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
            total_len += doc_len
            n_docs += 1

            tf = _term_frequencies(tokens, query_terms_set)

            for term in query_terms:
                if tf.get(term, 0) > 0:
                    document_frequencies[term] += 1

    avgdl = (total_len / n_docs) if n_docs > 0 else 0.0

    idf: Dict[str, float] = {
        term: _bm25_idf(n_docs, document_frequencies[term]) for term in query_terms
    }

    # PASS 2: compute scores and maintain a fixed-size top_k heap
    heap: List[Tuple[float, int, SearchHit]] = []

    with db_cursor() as cur:

        for dream_id, content in _fetch_rows_in_batches(cur, sql, batch_size):

            tokens = tokenise(content, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
            tf = _term_frequencies(tokens, query_terms_set)

            # Sum the BM25 score across query terms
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

            if score <= 0.0:
                continue

            content_value = content or ""

            hit = SearchHit(
                dream_id=dream_id,
                score=score,
                snippet=_build_snippet(content_value),
            )

            # Maintain the top_k heap
            if len(heap) < top_k:
                heapq.heappush(heap, (score, next(_hit_counter), hit))
            else:
                if score > heap[0][0]:
                    heapq.heapreplace(heap, (score, next(_hit_counter), hit))

    # Sort results by score descending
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


# ---------------------------------------------------------------------
# Vector search (pgvector)
# ---------------------------------------------------------------------

def vector_search(search_params: SearchParams) -> Dict[str, Any]:

    query = search_params.query
    top_k = search_params.top_k
    table = search_params.table

    # Embed the query text into a vector
    query_vec = embed_txt(query)

    # Convert to pgvector string format
    query_vec_str = "[" + ",".join(map(str, query_vec)) + "]"

    # Run the vector similarity search
    with db_cursor() as cur:

        cur.execute(
            f"""
            SELECT dream_id,
                   content,
                   1 - (embedding <=> %s) AS similarity
            FROM {table}
            WHERE embedding IS NOT NULL
            ORDER BY embedding <=> %s
            LIMIT %s;
            """,
            (query_vec_str, query_vec_str, top_k),
        )

        # Build the result list
        results: List[Dict[str, Any]] = []

        for dream_id, content, similarity in cur.fetchall():

            content_value = content or ""

            results.append({
                "dream_id": str(dream_id),
                "score": float(similarity),
                "similarity": float(similarity),
                "snippet": _build_snippet(content_value),
            })

    return {
        "query": query,
        "method": "vector",
        "results": results,
    }


# ---------------------------------------------------------------------
# Hybrid lexical + vector search
# ---------------------------------------------------------------------

def hybrid_search(search_params: SearchParams) -> Dict[str, Any]:

    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k

    # The number of candidates to fetch from each search mode
    lex_k = 50
    vec_k = 50

    # The blending weight (0.5 = equal weight)
    alpha = 0.5

    # Run lexical search
    lex_params = SearchParams(query=query, table=table, top_k=lex_k)
    lexical_result = bm25_search_indexed(lex_params)
    lexical_hits = lexical_result.get("results", []) or []

    # Run vector search
    vec_params = SearchParams(query=query, table=table, top_k=vec_k)
    vector_result = vector_search(vec_params)
    vector_hits = vector_result.get("results", []) or []

    # Prepare lexical scores
    lexical_raw_scores: Dict[str, float] = {}
    lexical_snippets: Dict[str, str] = {}

    max_lex_score = max(
        (float(hit.get("score", 0.0)) for hit in lexical_hits),
        default=1.0,
    ) or 1.0

    for hit in lexical_hits:

        dream_id = hit["dream_id"]
        raw_score = float(hit.get("score", 0.0))

        lexical_raw_scores[dream_id] = raw_score
        lexical_snippets[dream_id] = hit.get("snippet", "")

    # Normalise lexical scores to [0, 1]
    lexical_normalised: Dict[str, float] = {
        dream_id: (raw / max_lex_score) * alpha
        for dream_id, raw in lexical_raw_scores.items()
    }

    # Prepare vector scores
    vector_similarities: Dict[str, float] = {}
    vector_snippets: Dict[str, str] = {}

    for hit in vector_hits:

        dream_id = hit["dream_id"]
        similarity = float(hit.get("similarity", 0.0))

        # Clamp similarity into [0, 1]
        vector_similarities[dream_id] = max(0.0, min(1.0, similarity))
        vector_snippets[dream_id] = hit.get("snippet", "")

    # Blend scores into a final result set
    merged_keys = set(lexical_normalised.keys()) | set(vector_similarities.keys())
    results: List[Dict[str, Any]] = []

    for dream_id in merged_keys:

        lex_score = lexical_normalised.get(dream_id, 0.0)
        sim_01 = vector_similarities.get(dream_id, 0.0)

        # Weighted blend
        total_score = lex_score + (1.0 - alpha) * sim_01

        # Prefer lexical snippet, fall back to vector snippet
        snippet = lexical_snippets.get(dream_id) or vector_snippets.get(dream_id, "")

        results.append({
            "dream_id": dream_id,
            "score": total_score,
            "snippet": snippet,
            "lex_score": lexical_raw_scores.get(dream_id, 0.0),
            "semantic_similarity": sim_01 if dream_id in vector_similarities else None,
        })

    # Sort by total score descending
    results.sort(key=lambda item: item["score"], reverse=True)
    results = results[:top_k]

    return {
        "query": query,
        "method": "hybrid",
        "results": results,
    }


# The available search modes
SEARCH_MODES = {
    "indexed": bm25_search_indexed,
    "full_scan": bm25_search_full_scan,
    "vector": vector_search,
    "hybrid": hybrid_search,
}
