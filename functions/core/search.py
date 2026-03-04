import heapq
import itertools
import math
import re
from dataclasses import dataclass
<<<<<<< HEAD
from typing import Any, Callable, Dict, Iterable, List, Sequence, Tuple
from time import time
=======
from typing import Any, Dict, Iterable, List, Tuple
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

try:
    from .db_utils import db_cursor
    from .llm import embed_txt
except ImportError:
    from db_utils import db_cursor
    from llm import embed_txt

_DEFAULT_STOPWORDS: set[str] = {
    "the", "a", "an", "in", "on", "and", "or", "of", "to", "for", "with", "at",
    "by", "from", "is", "are", "was", "were", "be", "been", "it", "this", "that",
    "as", "but", "if", "then", "than", "so", "not", "no", "do", "does", "did",
    "i", "you", "we", "they", "he", "she", "them", "us", "my", "your", "our",
}

_SNIPPET_MAX_LENGTH = 200
_hit_counter = itertools.count()


class SearchParams:
    def __init__(
        self,
        query: str,
        table: str = "dreamscape",
        top_k: int = 20,
        drop_stopwords: bool = True,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        bm25_batch_size: int = 1000,
        lex_k: int = 50,
        vec_k: int = 50,
        alpha: float = 0.5,
        query_vec_str: str | None = None,
<<<<<<< HEAD
        mode: str=None,
        length_thresh: int=50,
        enable_seqscan: bool=True,
=======
        mode: str | None = None,
        length_min_chars: int = 0,
        length_max_chars: int | None = None,
        nsfw_filter: str = "all",
        enable_seqscan: bool = True,
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
    ):
        self.query = query
        self.table = table
        self.top_k = max(1, top_k)
        self.drop_stopwords = drop_stopwords

        self.bm25_k1 = bm25_k1
        self.bm25_b = bm25_b
        self.bm25_batch_size = max(1, bm25_batch_size)

        self.lex_k = max(1, lex_k)
        self.vec_k = max(1, vec_k)
        self.alpha = max(0.0, min(1.0, alpha))
        self.query_vec_str = query_vec_str

        # extras
        self.mode = mode
        self.length_min_chars = max(0, length_min_chars)
        self.length_max_chars = None if length_max_chars is None else max(0, length_max_chars)
        if self.length_max_chars is not None and self.length_max_chars < self.length_min_chars:
            self.length_max_chars = self.length_min_chars

        self.nsfw_filter = _validate_nsfw_filter(nsfw_filter)
        self.enable_seqscan = validate_bool(enable_seqscan)

    @classmethod
    def wrappa(cls, m: dict) -> "SearchParams":
        raw_length_min = _parse_optional_int(m.get("length_min_chars"))
        raw_length_thresh = _parse_optional_int(m.get("length_thresh"))
        length_min_chars = raw_length_min if raw_length_min is not None else (raw_length_thresh or 0)

        return cls(
<<<<<<< HEAD
            query = str(m.get("query", "")),
            table = str(m.get("table", "dreamscape")),
            top_k = int(m.get("top_k", 20)),
            drop_stopwords = validate_bool(m.get("drop_stopwords", True)),
            bm25_k1 = float(m.get("bm25_k1", 1.5)),
            bm25_b = float(m.get("bm25_b", 0.75)),
            bm25_batch_size = int(m.get("bm25_batch_size", 1000)),
            lex_k = int(m.get("lex_k", 50)),
            vec_k = int(m.get("vec_k", 50)),
            alpha = float(m.get("alpha", 0.8)),
            query_vec_str = m.get("query_vec_str", None),
            mode = str(m.get("mode", "indexed")),
            length_thresh=int(m.get("length_thresh", 100)),

            enable_seqscan=validate_bool(m.get("enable_seqscan", True))

=======
            query=str(m.get("query", "")).strip(),
            table=str(m.get("table", "dreamscape")),
            top_k=int(m.get("top_k", 20)),
            drop_stopwords=validate_bool(m.get("drop_stopwords", True)),
            bm25_k1=float(m.get("bm25_k1", 1.5)),
            bm25_b=float(m.get("bm25_b", 0.75)),
            bm25_batch_size=int(m.get("bm25_batch_size", 1000)),
            lex_k=int(m.get("lex_k", 50)),
            vec_k=int(m.get("vec_k", 50)),
            alpha=float(m.get("alpha", 0.8)),
            query_vec_str=m.get("query_vec_str", None),
            mode=str(m.get("mode", "indexed")),
            length_min_chars=length_min_chars,
            length_max_chars=_parse_optional_int(m.get("length_max_chars")),
            nsfw_filter=str(m.get("nsfw_filter", "all")),
            enable_seqscan=validate_bool(m.get("enable_seqscan", True)),
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
        )


@dataclass(frozen=True)
class SearchHit:
    dream_id: str
    score: float
    snippet: str
    nsfw: bool


def _parse_optional_int(value: Any) -> int | None:
    if value is None:
        return None

    txt = str(value).strip().lower()
    if txt in {"", "none", "null"}:
        return None

    try:
        return int(txt)
    except Exception:
        return None


def _validate_nsfw_filter(raw_value: str) -> str:
    value = str(raw_value or "all").strip().lower()
    if value in {"all", "sfw_only", "nsfw_only"}:
        return value
    return "all"


def validate_bool(input_txt: Any) -> bool:
    if isinstance(input_txt, str):
        return input_txt.strip().lower() == "true"
    if isinstance(input_txt, bool):
        return input_txt
    if isinstance(input_txt, (int, float)):
        return bool(input_txt)
    return False


def _column_name(column: str, alias: str | None) -> str:
    if alias:
        return f"{alias}.{column}"
    return column


def _build_filters_sql(search_params: SearchParams, *, alias: str | None = None) -> Tuple[str, List[Any]]:
    conditions: List[str] = []
    params: List[Any] = []

    content_length_col = _column_name("content_length", alias)
    nsfw_col = _column_name("nsfw", alias)

    conditions.append(f"{content_length_col} >= %s")
    params.append(search_params.length_min_chars)

    if search_params.length_max_chars is not None:
        conditions.append(f"{content_length_col} <= %s")
        params.append(search_params.length_max_chars)

    if search_params.nsfw_filter == "sfw_only":
        conditions.append(f"COALESCE({nsfw_col}, FALSE) = FALSE")
    elif search_params.nsfw_filter == "nsfw_only":
        conditions.append(f"COALESCE({nsfw_col}, FALSE) = TRUE")

    return " AND ".join(conditions), params


def _build_snippet(text: str, max_length: int = _SNIPPET_MAX_LENGTH) -> str:
    if len(text) <= max_length:
        return text
    return text[:max_length] + "..."


def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:
    if not text:
        return []

    tokens = re.findall(r"[a-z0-9]+", text.lower())

    if drop_stopwords:
        tokens = [token for token in tokens if token not in _DEFAULT_STOPWORDS]

    return tokens


def _term_frequencies(tokens: Iterable[str], query_terms_set: set[str]) -> Dict[str, int]:
    tf: Dict[str, int] = {}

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


def validateVectuh(search_params: SearchParams) -> SearchParams:
    if search_params.query_vec_str:
        return search_params

    search_params.query_vec_str = vec2pgvec(embed_txt(search_params.query))
    return search_params


def _fetch_rows_in_batches(
    cur: Any,
    sql: str,
    batch_size: int,
    params: tuple | None = None,
) -> Iterable[Tuple[str, str, bool]]:
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)

    while True:
        batch = cur.fetchmany(batch_size)
        if not batch:
            break

        for dream_id, text, nsfw in batch:
            yield str(dream_id), (text or ""), bool(nsfw)


def bm25_search_indexed(search_params: SearchParams) -> Dict[str, Any]:
    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    drop_stopwords = search_params.drop_stopwords
<<<<<<< HEAD
    enable_seqscan = search_params.enable_seqscan
    length_thresh = search_params.length_thresh

=======
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
<<<<<<< HEAD
            "enable_seqscan": enable_seqscan,
            "drop_stopwords": drop_stopwords,
            "length_thresh": length_thresh,
=======
            "enable_seqscan": search_params.enable_seqscan,
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
            "method": "indexed_tsvector",
            "results": [],
            "error": None,
        }

    ts_query = " & ".join(query_tokens)
    filter_sql, filter_params = _build_filters_sql(search_params)

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if search_params.enable_seqscan else 'off'};")

        cur.execute(
            f"""
<<<<<<< HEAD
            SELECT 
=======
            SELECT
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
                dream_id,
                content,
                ts_rank(text_tokens, to_tsquery('english', %s)) AS score,
                COALESCE(nsfw, FALSE) AS nsfw
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s)
              AND {filter_sql}
            ORDER BY score DESC
            LIMIT %s;
            """,
<<<<<<< HEAD
            (ts_query, ts_query, length_thresh, top_k),
=======
            tuple([ts_query, ts_query] + filter_params + [top_k]),
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
        )

        hits: List[SearchHit] = []
        for dream_id, text, score, nsfw in cur.fetchall():
            text_value = text or ""
            hits.append(
                SearchHit(
                    dream_id=str(dream_id),
                    score=float(score),
<<<<<<< HEAD
                    snippet=_build_snippet(text_value)
=======
                    snippet=_build_snippet(text_value),
                    nsfw=bool(nsfw),
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
                )
            )

    return {
        "query": query,
        "query_tokens": query_tokens,
<<<<<<< HEAD
        "enable_seqscan": enable_seqscan,
        "drop_stopwords": drop_stopwords,
        "length_thresh": length_thresh,
=======
        "enable_seqscan": search_params.enable_seqscan,
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
        "method": "indexed_tsvector",
        "results": [hit.__dict__ for hit in hits],
        "error": None,
    }


<<<<<<< HEAD
def ts_indexed_v2(search_params: SearchParams) -> Dict[str, Any]:
    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    enable_seqscan = search_params.enable_seqscan
    length_thresh = search_params.length_thresh

    hits: List[SearchHit] = []
    err=None
    try:
        sql = f"""
        WITH q AS (
        SELECT websearch_to_tsquery('english', %s) AS tsq
        )
        SELECT
        d.dream_id,
        d.content,
        ts_rank_cd(d.text_tokens, q.tsq, 32) AS score
        FROM {table} d
        CROSS JOIN q
        WHERE d.text_tokens @@ q.tsq AND content_length >= %s
        --AND d.nsfw = false
        ORDER BY score DESC
        LIMIT %s;
        """
        
        with db_cursor() as cur:
            cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")

            cur.execute(sql, (query, length_thresh, top_k))
            for dream_id, text, score in cur.fetchall():
                text_value = text or ""

                hits.append(
                    SearchHit(
                        dream_id=str(dream_id),
                        score=float(score),
                        snippet=_build_snippet(text_value)
                    )
                )
    except Exception as e:
        err = f"error: {e}"

    
    return {
        "query": query,
        "query_tokens": query.split(),
        "enable_seqscan": enable_seqscan,
        "method": "ts_indexed_v2",
        "length_thresh": length_thresh,
        "results": [hit.__dict__ for hit in hits],
        "error": err
    }



# ---------------------------------------------------------------------
# BM25: full-table scan path
# ---------------------------------------------------------------------

# def bm25_search_full_scan(search_params: SearchParams) -> Dict[str, Any]:
#     """
#     Full-table BM25 scan.

#     - No indices required.
#     - Two passes: first computes N / avgdl / df(query terms),
#       second computes scores and keeps a top_k heap.
#     """

#     query = search_params.query
#     table = search_params.table
#     top_k = search_params.top_k
#     batch_size = search_params.bm25_batch_size
#     k1 = search_params.bm25_k1
#     b = search_params.bm25_b
#     drop_stopwords = search_params.drop_stopwords
#     enable_seqscan = search_params.enable_seqscan

#     query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
#     if not query_tokens:
#         return {
#             "query": query,
#             "query_tokens": [],
#             "stats": {},
#             "results": [],
#         }
=======
def bm25_search_full_scan(search_params: SearchParams) -> Dict[str, Any]:
    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    batch_size = search_params.bm25_batch_size
    k1 = search_params.bm25_k1
    b = search_params.bm25_b
    drop_stopwords = search_params.drop_stopwords

    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "stats": {},
            "enable_seqscan": search_params.enable_seqscan,
            "results": [],
            "error": None,
        }
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

#     query_term_frequencies: Dict[str, int] = {}
#     for token in query_tokens:
#         query_term_frequencies[token] = query_term_frequencies.get(token, 0) + 1

#     query_terms = list(query_term_frequencies.keys())
#     query_terms_set = set(query_terms)

    filter_sql, filter_params = _build_filters_sql(search_params)
    sql = f"SELECT dream_id, content, COALESCE(nsfw, FALSE) FROM {table} WHERE {filter_sql};"
    sql_params = tuple(filter_params)

<<<<<<< HEAD

#     sql = f"SELECT dream_id, content FROM {table} WHERE content_length >= %s;"

#     # ------------------------------------------------------------------
#     # ------------------------------------------------------------------
#     # PASS 1: compute df for query terms and average document length
#     # ------------------------------------------------------------------
#     # ------------------------------------------------------------------
#     document_frequencies: Dict[str, int] = {term: 0 for term in query_terms}
#     n_docs = 0
#     total_len = 0

#     with db_cursor() as cur:
#         cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
#         for _dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size, (search_params.length_thresh,)):
#             tokens = tokenise(text, drop_stopwords=drop_stopwords)
=======
    document_frequencies: Dict[str, int] = {term: 0 for term in query_terms}
    n_docs = 0
    total_len = 0

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if search_params.enable_seqscan else 'off'};")
        for _dream_id, text, _nsfw in _fetch_rows_in_batches(cur, sql, batch_size, sql_params):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

#             doc_len = len(tokens)
#             total_len += doc_len
#             n_docs += 1

#             tf = _term_frequencies(tokens, query_terms_set)
#             for term in query_terms:
#                 if tf.get(term, 0) > 0:
#                     document_frequencies[term] += 1

#     avgdl = (total_len / n_docs) if n_docs > 0 else 0.0

#     idf: Dict[str, float] = {
#         term: _bm25_idf(n_docs, document_frequencies[term]) for term in query_terms
#     }

<<<<<<< HEAD
#     # ------------------------------------------------------------------
#     # ------------------------------------------------------------------
#     # PASS 2: compute scores and maintain a fixed-size top_k heap
#     # ------------------------------------------------------------------
#     # ------------------------------------------------------------------
#     heap: List[Tuple[float, int, SearchHit]] = []
    
#     with db_cursor() as cur:
#         cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
#         for dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size, (search_params.length_thresh,)):
#             tokens = tokenise(text, drop_stopwords=drop_stopwords)
#             doc_len = len(tokens)
=======
    heap: List[Tuple[float, int, SearchHit]] = []

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if search_params.enable_seqscan else 'off'};")
        for dream_id, text, nsfw in _fetch_rows_in_batches(cur, sql, batch_size, sql_params):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

#             tf = _term_frequencies(tokens, query_terms_set)

#             score = 0.0
#             for term in query_terms:
#                 term_score = _bm25_term_score(
#                     tf=tf.get(term, 0),
#                     doc_len=doc_len,
#                     avgdl=avgdl,
#                     idf=idf[term],
#                     k1=k1,
#                     b=b,
#                 )
#                 score += term_score * float(query_term_frequencies.get(term, 1))

#             if score <= 0.0:
#                 continue

<<<<<<< HEAD
#             text_value = text or ""

#             hit = SearchHit(
#                 dream_id=dream_id,
#                 score=score,
#                 snippet=_build_snippet(text_value),
#             )

#             if len(heap) < top_k:
#                 heapq.heappush(heap, (score, next(_hit_counter), hit))
#             else:
#                 if score > heap[0][0]:
#                     heapq.heapreplace(heap, (score, next(_hit_counter), hit))
=======
            text_value = text or ""
            hit = SearchHit(
                dream_id=dream_id,
                score=score,
                snippet=_build_snippet(text_value),
                nsfw=bool(nsfw),
            )

            if len(heap) < top_k:
                heapq.heappush(heap, (score, next(_hit_counter), hit))
            elif score > heap[0][0]:
                heapq.heapreplace(heap, (score, next(_hit_counter), hit))
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a

#     hits: List[SearchHit] = [
#         entry[2] for entry in sorted(heap, key=lambda entry: entry[0], reverse=True)
#     ]

<<<<<<< HEAD
#     return {
#         "query": query,
#         "query_tokens": query_tokens,
#         "enable_seqscan": enable_seqscan,
#         "stats": {
#             "n_docs": n_docs,
#             "avgdl": avgdl,
#             "df": document_frequencies,
#             "idf": idf,
#             "k1": k1,
#             "b": b,
#             "drop_stopwords": drop_stopwords,
#         },
#         "results": [hit.__dict__ for hit in hits],
#     }


# ---------------------------------------------------------------------
# Vector search (pgvector)
# ---------------------------------------------------------------------


def vector_search(search_params: SearchParams) -> Dict[str, List[Dict[str, Any] | Any]]:
    """
    Vector similarity search using pgvector.
    search_params = validateVectuh(search_params)
    Returns a list of small dicts, ready to be merged into a hybrid search
    representation.
    """
    time_embed_0 = time()
=======
    return {
        "query": query,
        "query_tokens": query_tokens,
        "enable_seqscan": search_params.enable_seqscan,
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
        "error": None,
    }


def vector_search(search_params: SearchParams) -> Dict[str, Any]:
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
    search_params = validateVectuh(search_params)
    time_embed = time() - time_embed_0

    query = search_params.query
    query_vec_str = search_params.query_vec_str
    top_k = search_params.top_k
    table = search_params.table

    res: Dict[str, Any] = {
        "query": query,
        "method": "vector",
        "top_k": top_k,
<<<<<<< HEAD
        "enable_seqscan": enable_seqscan,
        "time_embed": time_embed,
=======
        "enable_seqscan": search_params.enable_seqscan,
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
        "results": [],
        "error": None,
    }

    filter_sql, filter_params = _build_filters_sql(search_params)

    try:
        with db_cursor() as cur:
            cur.execute(f"SET enable_seqscan = {'on' if search_params.enable_seqscan else 'off'};")

            sql = f"""
            SELECT
                dream_id,
                content,
<<<<<<< HEAD
                1 - (embedding <=> %s) AS similarity
=======
                1 - (embedding <=> %s) AS similarity,
                COALESCE(nsfw, FALSE) AS nsfw
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
            FROM {table}
            WHERE embedding IS NOT NULL
              AND {filter_sql}
            ORDER BY embedding <=> %s
            LIMIT %s;
            """
            cur.execute(
                sql,
                tuple([query_vec_str] + filter_params + [query_vec_str, top_k]),
            )

            results: List[Dict[str, Any]] = []
            for dream_id, text, similarity, nsfw in cur.fetchall():
                text_value = text or ""
                similarity_value = float(similarity)
                results.append(
                    {
                        "dream_id": str(dream_id),
                        "similarity": similarity_value,
                        "score": similarity_value,
                        "snippet": _build_snippet(text_value),
                        "nsfw": bool(nsfw),
                    }
                )

            res["results"] = results

    except Exception as e:
        res["error"] = str(e)

    return res


def hybrid_search(search_params: SearchParams) -> Dict[str, Any]:
    final_results: Dict[str, Any] = {
        "method": "hybrid",
        "results": [],
        "enable_seqscan": search_params.enable_seqscan,
        "error": None,
    }

    try:
        search_params = validateVectuh(search_params)
        query = search_params.query
        table = search_params.table
        top_k = search_params.top_k
        lex_k = search_params.lex_k
        vec_k = search_params.vec_k
        alpha = search_params.alpha

        final_results["query"] = query
        final_results["alpha"] = alpha

        lexical_params = SearchParams(
            query=query,
            table=table,
            top_k=lex_k,
            drop_stopwords=search_params.drop_stopwords,
            length_min_chars=search_params.length_min_chars,
            length_max_chars=search_params.length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=search_params.enable_seqscan,
        )
        lexical_result = bm25_search_indexed(lexical_params)
        lexical_hits = lexical_result.get("results", []) or []

        vector_params = SearchParams(
            query=query,
            table=table,
            top_k=vec_k,
            query_vec_str=search_params.query_vec_str,
            length_min_chars=search_params.length_min_chars,
            length_max_chars=search_params.length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=search_params.enable_seqscan,
        )
        vector_hits = vector_search(vector_params).get("results", [])

        lexical_raw_scores: Dict[str, float] = {}
        lexical_snippets: Dict[str, str] = {}
        lexical_nsfw: Dict[str, bool] = {}

        max_lex_score = max(
            (float(hit.get("score", 0.0)) for hit in lexical_hits),
            default=1.0,
        ) or 1.0

        lex_norm: Dict[str, float] = {}
        for hit in lexical_hits:
            dream_id = hit["dream_id"]
            raw_score = float(hit.get("score", 0.0))
            snippet = hit.get("snippet", "")

            lexical_raw_scores[dream_id] = raw_score
            lexical_snippets[dream_id] = snippet
            lexical_nsfw[dream_id] = bool(hit.get("nsfw", False))
            lex_norm[dream_id] = raw_score / max_lex_score

        vector_similarities: Dict[str, float] = {}
        vector_snippets: Dict[str, str] = {}
        vector_nsfw: Dict[str, bool] = {}

        for hit in vector_hits:
            dream_id = hit["dream_id"]
            similarity = float(hit.get("similarity", 0.0))
            snippet = hit.get("snippet", "")

            similarity_01 = max(0.0, min(1.0, similarity))

            vector_similarities[dream_id] = similarity_01
            vector_snippets[dream_id] = snippet
            vector_nsfw[dream_id] = bool(hit.get("nsfw", False))

        merged_keys = set(lex_norm.keys()) | set(vector_similarities.keys())
        results: List[Dict[str, Any]] = []

        for dream_id in merged_keys:
            lex_01 = lex_norm.get(dream_id, 0.0)
            sim_01 = vector_similarities.get(dream_id, 0.0)
            total_score = alpha * lex_01 + (1.0 - alpha) * sim_01

            snippet = lexical_snippets.get(dream_id) or vector_snippets.get(dream_id, "")
            is_nsfw = lexical_nsfw.get(dream_id, vector_nsfw.get(dream_id, False))

            results.append(
                {
                    "dream_id": dream_id,
                    "hybrid_score": total_score,
                    "score": total_score,
                    "snippet": snippet,
                    "nsfw": bool(is_nsfw),
                    "lex_score": lexical_raw_scores.get(dream_id, 0.0),
                    "semantic_similarity": sim_01,
                }
            )

        results.sort(key=lambda item: item["hybrid_score"], reverse=True)
        final_results["results"] = results[:top_k]

    except Exception as e:
        final_results["error"] = str(e)

    return final_results


SEARCH_MODES = {
    "indexed": bm25_search_indexed,
    "indexed2": ts_indexed_v2,
    #"full_scan": bm25_search_full_scan,
    "vector": vector_search,
    "hybrid": hybrid_search,
<<<<<<< HEAD
}   


if __name__ == "__main__":
    p = SearchParams(query="test")
    print(p.enable_seqscan)
    
=======
}
>>>>>>> 371082e831f39c1f0ab8032acebabd49e7d89f2a
