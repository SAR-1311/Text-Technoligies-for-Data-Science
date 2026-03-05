import heapq
import itertools
import math
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Sequence, Tuple
from time import time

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
        batch_size: int = 20,
        offset: int = 0,
        drop_stopwords: bool = True,
        bm25_k1: float = 1.5,
        bm25_b: float = 0.75,
        bm25_batch_size: int = 1000,
        lex_k: int = 50,
        vec_k: int = 50,
        alpha: float = 0.7,
        query_vec_str: str | None = None,
        mode: str | None = None,
        length_min_chars: int = 10,
        length_max_chars: int | None = None,
        nsfw_filter: str = "all",
        enable_seqscan: bool = True,
        rrf_k: int=60,
    ):
        self.query = query
        self.table = table
        self.batch_size = min(100, max(1, batch_size))
        self.offset = max(0, offset)
        # Backward-compatible alias used by older code paths.
        self.top_k = self.batch_size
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
        self.rrf_k = rrf_k

    @classmethod
    def wrappa(cls, m: dict) -> "SearchParams":
        raw_length_min = _parse_optional_int(m.get("length_min_chars"))
        raw_length_thresh = _parse_optional_int(m.get("length_thresh"))
        length_min_chars = raw_length_min if raw_length_min is not None else (raw_length_thresh or 0)
        raw_batch_size = _parse_optional_int(m.get("batch_size"))
        raw_top_k = _parse_optional_int(m.get("top_k"))
        batch_size = raw_batch_size if raw_batch_size is not None else (raw_top_k or 20)
        offset = _parse_optional_int(m.get("offset")) or 0

        return cls(
            query=str(m.get("query", "")).strip(),
            table=str(m.get("table", "dreamscape")),
            batch_size=batch_size,
            offset=offset,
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
            rrf_k=int(m.get("rrf_k", 60)),
        )


def _paginate_scored_results(
    results: List[Dict[str, Any]],
    *,
    offset: int,
    batch_size: int,
) -> Tuple[List[Dict[str, Any]], bool, int]:
    start = max(0, offset)
    end = start + max(1, batch_size)
    page = results[start:end]
    has_more = end < len(results)
    next_offset = end if has_more else start
    return page, has_more, next_offset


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


# def _term_frequencies(tokens: Iterable[str], query_terms_set: set[str]) -> Dict[str, int]:
#     tf: Dict[str, int] = {}

#     for token in tokens:
#         if token in query_terms_set:
#             tf[token] = tf.get(token, 0) + 1

#     return tf


# def _bm25_idf(n_docs: int, df: int) -> float:
#     return math.log(1.0 + (n_docs - df + 0.5) / (df + 0.5))


# def _bm25_term_score(
#     *,
#     tf: int,
#     doc_len: int,
#     avgdl: float,
#     idf: float,
#     k1: float,
#     b: float,
# ) -> float:
#     if tf <= 0:
#         return 0.0

#     if avgdl <= 0.0:
#         avgdl = 1.0

#     denom = tf + k1 * (1.0 - b + b * (doc_len / avgdl))
#     return idf * (tf * (k1 + 1.0)) / denom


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
    batch_size = search_params.batch_size
    offset = search_params.offset
    drop_stopwords = search_params.drop_stopwords
    enable_seqscan = search_params.enable_seqscan
    length_min_chars = search_params.length_min_chars
    length_max_chars = search_params.length_max_chars

    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "enable_seqscan": enable_seqscan,
            "drop_stopwords": drop_stopwords,
            "length_min_chars": length_min_chars,
            "length_max_chars": length_max_chars,
            "method": "indexed_tsvector",
            "results": [],
            "batch_size": batch_size,
            "offset": offset,
            "next_offset": offset,
            "has_more": False,
            "error": None,
        }

    ts_query = " & ".join(query_tokens)
    filter_sql, filter_params = _build_filters_sql(search_params)

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if search_params.enable_seqscan else 'off'};")

        cur.execute(
            f"""
            SELECT 
                dream_id,
                content,
                ts_rank_cd(text_tokens, to_tsquery('english', %s), 32) AS score,
                COALESCE(nsfw, FALSE) AS nsfw
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s)
              AND {filter_sql}
            ORDER BY score DESC
            LIMIT %s OFFSET %s;
            """,
            tuple([ts_query, ts_query] + filter_params + [batch_size + 1, offset]),
        )

        hits: List[dict[str,Any]] = []
        for dream_id, text, score, nsfw in cur.fetchall():
            text_value = text or ""
            hits.append(
                {
                    "dream_id":str(dream_id),
                    "score": float(score),
                    "lex_score": float(score),
                    "snippet": _build_snippet(text_value),
                    "nsfw": bool(nsfw)
                }
            )
        has_more = len(hits) > batch_size
        if has_more:
            hits = hits[:batch_size]
        next_offset = offset + batch_size if has_more else offset

    return {
        "query": query,
        "query_tokens": query_tokens,
        "enable_seqscan": enable_seqscan,
        "drop_stopwords": drop_stopwords,
        "length_min_chars": length_min_chars,
        "length_max_chars": length_max_chars,
        "method": "indexed_tsvector",
        "results": hits,
        "batch_size": batch_size,
        "offset": offset,
        "next_offset": next_offset,
        "has_more": has_more,
        "error": None,
    }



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
    search_params = validateVectuh(search_params)
    time_embed = time() - time_embed_0

    query = search_params.query
    query_vec_str = search_params.query_vec_str
    batch_size = search_params.batch_size
    offset = search_params.offset
    table = search_params.table
    enable_seqscan = search_params.enable_seqscan

    res: Dict[str, Any] = {
        "query": query,
        "method": "vector",
        "batch_size": batch_size,
        "offset": offset,
        "next_offset": offset,
        "has_more": False,
        "enable_seqscan": enable_seqscan,
        "time_embed": time_embed,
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
                1 - (embedding <=> %s) AS similarity,
                COALESCE(nsfw, FALSE) AS nsfw
            FROM {table}
            WHERE embedding IS NOT NULL
              AND {filter_sql}
            ORDER BY embedding <=> %s
            LIMIT %s OFFSET %s;
            """

            time_vec_0 = time()
            cur.execute(
                sql,
                tuple([query_vec_str] + filter_params + [query_vec_str, batch_size + 1, offset]),
            )

            results: List[Dict[str, Any]] = []
            for dream_id, text, similarity, nsfw in cur.fetchall():
                text_value = text or ""
                similarity_value = float(similarity)
                results.append(
                    {
                        "dream_id": str(dream_id),
                        "semantic_similarity": similarity_value,
                        "score": similarity_value,
                        "snippet": _build_snippet(text_value),
                        "nsfw": bool(nsfw),
                    }
                )
            has_more = len(results) > batch_size
            if has_more:
                results = results[:batch_size]
            next_offset = offset + batch_size if has_more else offset
            time_vec = time() - time_vec_0
            res["results"] = results
            res["time_vec"] = time_vec
            res["has_more"] = has_more
            res["next_offset"] = next_offset

    except Exception as e:
        res["error"] = str(e)

    return res


def hybrid_search(search_params: SearchParams) -> Dict[str, Any]:
    final_results = {"error": None}

    try:
        time_embed_0 = time()
        search_params = validateVectuh(search_params)
        time_embed = time() - time_embed_0
        query = search_params.query
        table = search_params.table
        batch_size = search_params.batch_size
        offset = search_params.offset
        lex_k = search_params.lex_k
        vec_k = search_params.vec_k
        alpha = search_params.alpha
        length_max_chars = search_params.length_max_chars
        length_min_chars = search_params.length_min_chars
        enable_seqscan = search_params.enable_seqscan


        final_results["query"] = query
        final_results["alpha"] = alpha

        final_results: Dict[str, Any] = {
            "method": "hybrid",
            "results": [],
            "batch_size": batch_size,
            "offset": offset,
            "next_offset": offset,
            "has_more": False,
            "length_min_chars": length_min_chars,
            "length_max_chars": length_max_chars,
            "enable_seqscan": enable_seqscan,
            "time_embed": time_embed,
            "error": None,
        }

        lexical_params = SearchParams(
            query=query,
            table=table,
            batch_size=max(lex_k, offset + batch_size),
            drop_stopwords=search_params.drop_stopwords,
            length_min_chars=length_min_chars,
            length_max_chars=length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=enable_seqscan,
        )
        time_lex_t0 = time()
        lexical_result = bm25_search_indexed(lexical_params)
        time_lex = time() - time_lex_t0

        lexical_hits = lexical_result.get("results", []) or []

        vector_params = SearchParams(
            query=query,
            table=table,
            batch_size=max(vec_k, offset + batch_size),
            query_vec_str=search_params.query_vec_str,
            length_min_chars=length_min_chars,
            length_max_chars=length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=enable_seqscan,
        )
        time_vec_t0 = time()
        vector_hits = vector_search(vector_params).get("results", [])
        time_vec = time() - time_vec_t0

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
            similarity = float(
                hit.get("semantic_similarity", hit.get("similarity", 0.0)),
            )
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
        page_results, has_more, next_offset = _paginate_scored_results(
            results,
            offset=offset,
            batch_size=batch_size,
        )
        final_results["results"] = page_results
        final_results["batch_size"] = batch_size
        final_results["offset"] = offset
        final_results["next_offset"] = next_offset
        final_results["has_more"] = has_more
        final_results["time_lex"] = time_lex
        final_results["time_vec"] = time_vec

    except Exception as e:
        final_results["error"] = str(e)

    return final_results


def hybrid_search_rrf(search_params: SearchParams) -> Dict[str, Any]:
    time_embed_0 = time()
    search_params = validateVectuh(search_params)
    time_embed = time() - time_embed_0
    query = search_params.query
    table = search_params.table
    batch_size = search_params.batch_size
    offset = search_params.offset
    lex_k = search_params.lex_k
    vec_k = search_params.vec_k
    alpha = search_params.alpha
    rrf_k = max(1, int(search_params.rrf_k))
    length_min_chars = search_params.length_min_chars
    length_max_chars = search_params.length_max_chars
    enable_seqscan = search_params.enable_seqscan

    final_results: Dict[str, Any] = {
        "method": "hybrid-rrf",
        "query": query,
        "rrf_k": rrf_k,
        "alpha": alpha,
        "results": [],
        "batch_size": batch_size,
        "offset": offset,
        "next_offset": offset,
        "has_more": False,
        "length_min_chars": length_min_chars,
        "length_max_chars": length_max_chars,
        "enable_seqscan": enable_seqscan,
        "time_embed": time_embed,
        "error": None,
    }

    try:
        lexical_params = SearchParams(
            query=query,
            table=table,
            batch_size=max(lex_k, offset + batch_size),
            drop_stopwords=search_params.drop_stopwords,
            length_min_chars=length_min_chars,
            length_max_chars=length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=enable_seqscan,
        )

        vector_params = SearchParams(
            query=query,
            table=table,
            batch_size=max(vec_k, offset + batch_size),
            query_vec_str=search_params.query_vec_str,
            length_min_chars=length_min_chars,
            length_max_chars=length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=enable_seqscan,
        )

        time_lex_t0 = time()
        lexical_hits = bm25_search_indexed(lexical_params).get("results", []) or []
        time_lex = time() - time_lex_t0

        time_vec_t0 = time()
        vector_hits = vector_search(vector_params).get("results", []) or []
        time_vec = time() - time_vec_t0

        lex_rank: Dict[str, int] = {}
        vec_rank: Dict[str, int] = {}

        lex_id_doc: Dict[str, Dict[str, Any]] = {}
        vec_id_doc: Dict[str, Dict[str, Any]] = {}

        for i, lex_hit in enumerate(lexical_hits, start=1):
            dream_id = str(lex_hit["dream_id"])
            if dream_id not in lex_rank: 
                lex_rank[dream_id] = i
                lex_id_doc[dream_id] = lex_hit

        for i, vec_hit in enumerate(vector_hits, start=1):
            dream_id = str(vec_hit["dream_id"])
            if dream_id not in vec_rank:
                vec_rank[dream_id] = i
                vec_id_doc[dream_id] = vec_hit

        merged_ids = set(lex_rank.keys()) | set(vec_rank.keys())
        rrf_results: List[Dict[str, Any]] = []

        for dream_id in merged_ids:
            lex_rrf_part = alpha * (1.0 / (rrf_k + lex_rank[dream_id])) if dream_id in lex_rank else 0
            vec_rrf_part = (1.0 - alpha) * (1.0 / (rrf_k + vec_rank[dream_id])) if dream_id in vec_rank else 0
            rrf_score = lex_rrf_part + vec_rrf_part

            lex_hit = lex_id_doc.get(dream_id, {})
            vec_hit = vec_id_doc.get(dream_id, {})

            snippet = lex_hit.get("snippet") or vec_hit.get("snippet", "")
            nsfw = bool(lex_hit.get("nsfw", vec_hit.get("nsfw", False)))

            rrf_results.append(
                {
                    "dream_id": dream_id,
                    "rrf_score": rrf_score,
                    "score": rrf_score,
                    "snippet": snippet,
                    "nsfw": nsfw,
                    "lex_rank": lex_rank.get(dream_id),
                    "vec_rank": vec_rank.get(dream_id),
                    "lex_score": float(lex_hit.get("score", 0.0)) if lex_hit else 0.0,
                    "semantic_similarity": float(vec_hit.get("semantic_similarity", 0.0)) if vec_hit else 0.0,
                }
            )

        rrf_results.sort(key=lambda x: x["rrf_score"], reverse=True)

        page_results, has_more, next_offset = _paginate_scored_results(
            rrf_results,
            offset=offset,
            batch_size=batch_size,
        )
        final_results["results"] = page_results
        final_results["batch_size"] = batch_size
        final_results["offset"] = offset
        final_results["next_offset"] = next_offset
        final_results["has_more"] = has_more
        final_results["time_lex"] = time_lex
        final_results["time_vec"] = time_vec

    except Exception as e:
        final_results["error"] = str(e)

    return final_results    


def hybrid_search_rerank(search_params: SearchParams) -> Dict[str, Any]:
    query = search_params.query
    table = search_params.table
    batch_size = search_params.batch_size
    offset = search_params.offset
    lex_k = max(search_params.lex_k, offset + batch_size)
    alpha = search_params.alpha
    length_min_chars = search_params.length_min_chars
    length_max_chars = search_params.length_max_chars
    enable_seqscan = search_params.enable_seqscan

    final_results: Dict[str, Any] = {
        "method": "hybrid-rerank",
        "query": query,
        "alpha": alpha,
        "results": [],
        "batch_size": batch_size,
        "offset": offset,
        "next_offset": offset,
        "has_more": False,
        "length_min_chars": length_min_chars,
        "length_max_chars": length_max_chars,
        "enable_seqscan": enable_seqscan,
        "error": None,
    }

    try:
        t_embed_0 = time()
        search_params = validateVectuh(search_params)
        time_embed = time() - t_embed_0

        lexical_params = SearchParams(
            query=query,
            table=table,
            batch_size=lex_k,
            drop_stopwords=search_params.drop_stopwords,
            length_min_chars=length_min_chars,
            length_max_chars=length_max_chars,
            nsfw_filter=search_params.nsfw_filter,
            enable_seqscan=enable_seqscan,
        )

        t_lex_0 = time()
        lexical_hits = bm25_search_indexed(lexical_params).get("results", []) or []
        time_lex = time() - t_lex_0

        if not lexical_hits:
            final_results["time_embed"] = time_embed
            final_results["time_lex"] = time_lex
            final_results["time_vec"] = 0.0
            return final_results


        found_lex_ids: List[str] = [str(hit["dream_id"]) for hit in lexical_hits]

        t_vec_0 = time()
        sim_by_id: Dict[str, float] = {}

        with db_cursor() as cur:
            cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
            cur.execute(
                f"""
                SELECT
                    CAST(dream_id AS text) AS dream_id,
                    1 - (embedding <=> %s) AS similarity
                FROM {table}
                WHERE embedding IS NOT NULL
                  AND CAST(dream_id AS text) = ANY(%s);
                """,
                (search_params.query_vec_str, found_lex_ids),
            )

            for dream_id, similarity in cur.fetchall():
                sim = float(similarity) if similarity is not None else 0.0
                sim_by_id[str(dream_id)] = max(0.0, min(1.0, sim))

        time_vec = time() - t_vec_0

        max_lex_score = max((float(hit.get("score", 0.0)) for hit in lexical_hits), default=1.0) or 1.0

        reranked_results: List[Dict[str, Any]] = []
        for rank, hit in enumerate(lexical_hits, start=1):
            dream_id = str(hit["dream_id"])
            lex_raw = float(hit.get("score", 0.0))
            lex_norm = lex_raw / max_lex_score
            vec_sim = sim_by_id.get(dream_id, 0.0)

            rerank_score = alpha * lex_norm + (1.0 - alpha) * vec_sim

            reranked_results.append(
                {
                    "dream_id": dream_id,
                    "rerank_score": rerank_score,
                    "score": rerank_score,
                    "snippet": hit.get("snippet", ""),
                    "nsfw": bool(hit.get("nsfw", False)),
                    "lex_rank": rank,
                    "lex_score": lex_raw,
                    "semantic_similarity": vec_sim,
                }
            )

        reranked_results.sort(key=lambda x: (-x["rerank_score"], x["lex_rank"]))

        page_results, has_more, next_offset = _paginate_scored_results(
            reranked_results,
            offset=offset,
            batch_size=batch_size,
        )
        final_results["results"] = page_results
        final_results["batch_size"] = batch_size
        final_results["offset"] = offset
        final_results["next_offset"] = next_offset
        final_results["has_more"] = has_more
        final_results["time_embed"] = time_embed
        final_results["time_lex"] = time_lex
        final_results["time_vec"] = time_vec

    except Exception as e:
        final_results["error"] = str(e)

    return final_results


SEARCH_MODES = {
    "indexed": bm25_search_indexed,
    "vector": vector_search,
    "hybrid": hybrid_search,
    "rrf": hybrid_search_rrf,
    "rerank": hybrid_search_rerank,
}   



if __name__ == "__main__":
    p = SearchParams(query="test")
    print(p.enable_seqscan)
    
