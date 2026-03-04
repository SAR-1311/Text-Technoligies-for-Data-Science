import heapq
import itertools
import math
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Iterable, List, Sequence, Tuple

try:
    from .db_utils import db_cursor, db_connection
    from .llm import embed_txt
except ImportError:
    from db_utils import db_cursor, db_connection
    from llm import embed_txt

# ---------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------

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
        mode: str=None,
        length_thresh: int=100,
        enable_seqscan: bool=True
    ):
        self.query = query
        self.table = table
        self.top_k = top_k
        self.drop_stopwords = drop_stopwords
        self.length_thresh = length_thresh
        #bum25
        self.bm25_k1 = bm25_k1
        self.bm25_b = bm25_b
        self.bm25_batch_size = bm25_batch_size
        #vectuh
        self.lex_k = lex_k
        self.vec_k = vec_k
        self.alpha = alpha
        self.query_vec_str = query_vec_str

        self.mode = mode
        self.enable_seqscan = validate_bool(enable_seqscan)

    @classmethod
    def wrappa(cls, m: dict) -> "SearchParams":
        return cls(
            query = str(m.get("query", "")),
            table = str(m.get("table", "dreamscape")),
            top_k = int(m.get("top_k", 20)),
            drop_stopwords = str(m.get("drop_stopwords", "true")).lower() == "true",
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

        )



def validate_bool(input_txt: str) -> bool:
    if isinstance(input_txt, str):
        input_txt = input_txt.lower()
        if input_txt == "true":
            return True
        else:
            return False
    elif isinstance(input_txt, bool):
        return input_txt
    else:
        return False


# ---------------------------------------------------------------------
# Utility
# ---------------------------------------------------------------------

def _build_snippet(text: str, max_length: int = _SNIPPET_MAX_LENGTH) -> str:
    """
    Build a short snippet from a longer text.
    """
    """
    Build a short snippet from a longer text.
    """
    if len(text) <= max_length:
        return text
    return text[:max_length] + "…"


def tokenise(text: str, *, drop_stopwords: bool = True) -> List[str]:
    """
    Lowercase, alphanumeric tokeniser.
    """
    Lowercase, alphanumeric tokeniser.

    Keeps only `[a-z0-9]+` tokens and optionally removes a small English
    stopword set.
    """
    Keeps only `[a-z0-9]+` tokens and optionally removes a small English
    stopword set.
    """
    if not text:
        return []

    tokens = re.findall(r"[a-z0-9]+", text.lower())

    if drop_stopwords:
        tokens = [token for token in tokens if token not in _DEFAULT_STOPWORDS]

    return tokens


def _term_frequencies(tokens: Iterable[str], query_terms_set: set[str]) -> Dict[str, int]:
    """
    Count term frequencies only for query terms (keeps things fast and memory-light).
    """
    """
    Count term frequencies only for query terms (keeps things fast and memory-light).
    """
    tf: Dict[str, int] = {}

    for token in tokens:
        if token in query_terms_set:
            tf[token] = tf.get(token, 0) + 1

    return tf


def _bm25_idf(n_docs: int, df: int) -> float:
    """
    BM25+ style IDF (non-negative): log(1 + (N - df + 0.5) / (df + 0.5)).
    """
    """
    BM25+ style IDF (non-negative): log(1 + (N - df + 0.5) / (df + 0.5)).
    """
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
    """
    Compute the BM25 contribution of a single term for a single document.
    """
    """
    Compute the BM25 contribution of a single term for a single document.
    """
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
    params: tuple | None = None,
) -> Iterable[Tuple[str, str]]:
    """
    Stream (dream_id, text) rows from a cursor in fixed-size batches.
    """
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)

    while True:
        batch = cur.fetchmany(batch_size)
        if not batch:
            break

        for dream_id, text in batch:
            yield str(dream_id), (text or "")
        for dream_id, text in batch:
            yield str(dream_id), (text or "")


# ---------------------------------------------------------------------
# BM25: indexed tsvector path
# ---------------------------------------------------------------------

def bm25_search_indexed(search_params: SearchParams) -> Dict[str, Any]:
    """
    Index-optimised BM25 search using a PostgreSQL full-text index.

    - Uses text_tokens tsvector index if present.
    - Ranks candidates using ts_rank.
    - Returns a small result payload suitable for JSON serialisation.

    Parameters k1 and b are accepted for interface symmetry with the full-scan
    variant but are not used directly here (ranking is delegated to ts_rank).
    """
    """
    Index-optimised BM25 search using a PostgreSQL full-text index.

    - Uses text_tokens tsvector index if present.
    - Ranks candidates using ts_rank.
    - Returns a small result payload suitable for JSON serialisation.

    Parameters k1 and b are accepted for interface symmetry with the full-scan
    variant but are not used directly here (ranking is delegated to ts_rank).
    """

    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    drop_stopwords = search_params.drop_stopwords
    enable_seqscan = search_params.enable_seqscan


    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "enable_seqscan": enable_seqscan,
            "method": "indexed_tsvector",
            "results": [],
        }

    ts_query = " & ".join(query_tokens)

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
        
        cur.execute(
            f"""
            SELECT 
            SELECT 
                dream_id,
                content,
                ts_rank(text_tokens, to_tsquery('english', %s)) AS score
            FROM {table}
            WHERE text_tokens @@ to_tsquery('english', %s) AND content_length >= %s
            ORDER BY score DESC
            LIMIT %s;
            """,
            (ts_query, ts_query, search_params.length_thresh, top_k),
        )

        hits: List[SearchHit] = []
        for dream_id, text, score in cur.fetchall():
            text_value = text or ""
        for dream_id, text, score in cur.fetchall():
            text_value = text or ""

            hits.append(
                SearchHit(
                    dream_id=str(dream_id),
                    score=float(score),
                    snippet=_build_snippet(text_value),
                    snippet=_build_snippet(text_value),
                )
            )

    return {
        "query": query,
        "query_tokens": query_tokens,
        "enable_seqscan": enable_seqscan,
        "method": "indexed_tsvector",
        "results": [hit.__dict__ for hit in hits],
    }


# ---------------------------------------------------------------------
# BM25: full-table scan path
# ---------------------------------------------------------------------

def bm25_search_full_scan(search_params: SearchParams) -> Dict[str, Any]:
    """
    Full-table BM25 scan.

    - No indices required.
    - Two passes: first computes N / avgdl / df(query terms),
      second computes scores and keeps a top_k heap.
    """
    """
    Full-table BM25 scan.

    - No indices required.
    - Two passes: first computes N / avgdl / df(query terms),
      second computes scores and keeps a top_k heap.
    """

    query = search_params.query
    table = search_params.table
    top_k = search_params.top_k
    batch_size = search_params.bm25_batch_size
    k1 = search_params.bm25_k1
    b = search_params.bm25_b
    batch_size = search_params.bm25_batch_size
    k1 = search_params.bm25_k1
    b = search_params.bm25_b
    drop_stopwords = search_params.drop_stopwords
    enable_seqscan = search_params.enable_seqscan

    query_tokens = tokenise(query, drop_stopwords=drop_stopwords)
    if not query_tokens:
        return {
            "query": query,
            "query_tokens": [],
            "stats": {},
            "results": [],
        }

    query_term_frequencies: Dict[str, int] = {}
    for token in query_tokens:
        query_term_frequencies[token] = query_term_frequencies.get(token, 0) + 1

    query_terms = list(query_term_frequencies.keys())
    query_terms_set = set(query_terms)



    sql = f"SELECT dream_id, content FROM {table} WHERE content_length >= %s;"

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # PASS 1: compute df for query terms and average document length
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    document_frequencies: Dict[str, int] = {term: 0 for term in query_terms}
    n_docs = 0
    total_len = 0

    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
        for _dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size, (search_params.length_thresh,)):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)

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

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    # PASS 2: compute scores and maintain a fixed-size top_k heap
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    heap: List[Tuple[float, int, SearchHit]] = []
    
    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")
        for dream_id, text in _fetch_rows_in_batches(cur, sql, batch_size, (search_params.length_thresh,)):
            tokens = tokenise(text, drop_stopwords=drop_stopwords)
            doc_len = len(tokens)

            tf = _term_frequencies(tokens, query_terms_set)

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

            text_value = text or ""
            text_value = text or ""

            hit = SearchHit(
                dream_id=dream_id,
                score=score,
                snippet=_build_snippet(text_value),
                snippet=_build_snippet(text_value),
            )

            if len(heap) < top_k:
                heapq.heappush(heap, (score, next(_hit_counter), hit))
            else:
                if score > heap[0][0]:
                    heapq.heapreplace(heap, (score, next(_hit_counter), hit))

    hits: List[SearchHit] = [
        entry[2] for entry in sorted(heap, key=lambda entry: entry[0], reverse=True)
    ]

    return {
        "query": query,
        "query_tokens": query_tokens,
        "enable_seqscan": enable_seqscan,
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

def vector_search(search_params: SearchParams) -> Dict[str, List[Dict[str, Any] | Any]]:
    """
    Vector similarity search using pgvector.
def vector_search(search_params: SearchParams) -> Dict[str, List[Dict[str, Any] | Any]]:
    """
    Vector similarity search using pgvector.

    Returns a list of small dicts, ready to be merged into a hybrid search
    representation.
    """
    search_params = validateVectuh(search_params)
    Returns a list of small dicts, ready to be merged into a hybrid search
    representation.
    """
    search_params = validateVectuh(search_params)
    query = search_params.query
    query_vec_str = search_params.query_vec_str
    query_vec_str = search_params.query_vec_str
    top_k = search_params.top_k
    table = search_params.table
    enable_seqscan = search_params.enable_seqscan

    res = {
        "query": query,
        "method": "vector",
        "top_k": top_k,
        "enable_seqscan": enable_seqscan,
        "results": [],
        "error": None
    }

    try:
        with db_cursor() as cur:
            cur.execute(f"SET enable_seqscan = {'on' if enable_seqscan else 'off'};")

            sql = f"""
            SELECT dream_id,
                content,
                1 - (embedding <=> %s) AS similarity
                content,
                1 - (embedding <=> %s) AS similarity
            FROM {table}
            WHERE embedding IS NOT NULL AND content_length >= %s
            ORDER BY embedding <=> %s
            LIMIT %s;
            """
            cur.execute(sql, (query_vec_str, search_params.length_thresh, query_vec_str, top_k))

            results: List[Dict[str, Any]] = []

            for dream_id, text, similarity in cur.fetchall():
                text_value = text or ""
            for dream_id, text, similarity in cur.fetchall():
                text_value = text or ""

                results.append(
                    {
                        "dream_id": str(dream_id),
                        "similarity": float(similarity),
                        "snippet": _build_snippet(text_value),
                    }
                )

            res["results"] = results

    except Exception as e:
        res["error"] = e

    

    return res



# ---------------------------------------------------------------------
# Hybrid lexical + vector search
# ---------------------------------------------------------------------

def hybrid_search(search_params: SearchParams) -> Dict[str, Any]:
    """
    Hybrid lexical + vector search.

    - Runs BM25 over a pre-tokenised tsvector column.
    - Runs vector similarity search over pgvector embeddings.
    - Normalises lexical scores and blends with vector similarity using weight alpha.

    The final score is:

        score = alpha * normalised_lex_score + (1 - alpha) * similarity_01

    where `normalised_lex_score` and `similarity_01` are both in [0, 1].
    """
    enable_seqscan = search_params.enable_seqscan
    final_results = {
        "method": "hybrid",
        "results": [],
        "enable_seqscan": enable_seqscan,
        "error": None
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
        final_results["query"] = query
        final_results["alpha"] = alpha

        # Lexical search
        lexical_params = SearchParams(
            query=query,
            table=table,
            top_k=lex_k,
            drop_stopwords=search_params.drop_stopwords,
            length_thresh=search_params.length_thresh,
            enable_seqscan=enable_seqscan,
        )
        lexical_result = bm25_search_indexed(lexical_params)
        lexical_hits = lexical_result.get("results", []) or []

        # Vector search
        vector_params = SearchParams(
            query=query,
            table=table,
            top_k=vec_k,
            query_vec_str=search_params.query_vec_str,
            length_thresh=search_params.length_thresh,
            enable_seqscan=enable_seqscan,
        )
        vector_hits = vector_search(vector_params)["results"]


        # normalize lex scores
        lexical_raw_scores: Dict[str, float] = {}
        lexical_snippets: Dict[str, str] = {}

        max_lex_score = max(
            (float(hit.get("score", 0.0)) for hit in lexical_hits),
            default=1.0,
        ) or 1.0
        max_lex_score = max(
            (float(hit.get("score", 0.0)) for hit in lexical_hits),
            default=1.0,
        ) or 1.0

        lex_norm: Dict[str,float] = {}
        for hit in lexical_hits:
            dream_id = hit["dream_id"]
            raw_score = float(hit.get("score", 0.0))
            snippet = hit.get("snippet", "")

            lexical_raw_scores[dream_id] = raw_score
            lexical_snippets[dream_id] = snippet
            lex_norm[dream_id] = raw_score / max_lex_score

        

        # vecscores
        vector_similarities: Dict[str, float] = {}
        vector_snippets: Dict[str, str] = {}

        for hit in vector_hits:
            dream_id = hit["dream_id"]
            similarity = float(hit.get("similarity", 0.0))
            snippet = hit.get("snippet", "")

            similarity_01 = max(0.0, min(1.0, similarity))
        for hit in vector_hits:
            dream_id = hit["dream_id"]
            similarity = float(hit.get("similarity", 0.0))
            snippet = hit.get("snippet", "")

            similarity_01 = max(0.0, min(1.0, similarity))

            vector_similarities[dream_id] = similarity_01
            vector_snippets[dream_id] = snippet
            vector_similarities[dream_id] = similarity_01
            vector_snippets[dream_id] = snippet

        # ------------------------------------------------------------------
        # Blend scores into a final result set
        # ------------------------------------------------------------------
        merged_keys = set(lex_norm.keys()) | set(vector_similarities.keys())

        results: List[Dict[str, Any]] = []
        # ------------------------------------------------------------------
        # Blend scores into a final result set
        # ------------------------------------------------------------------
        merged_keys = set(lex_norm.keys()) | set(vector_similarities.keys())

        results: List[Dict[str, Any]] = []

        for dream_id in merged_keys:
            lex_01 = lex_norm.get(dream_id, 0.0)
            sim_01 = vector_similarities.get(dream_id, 0.0)
        for dream_id in merged_keys:
            lex_01 = lex_norm.get(dream_id, 0.0)
            sim_01 = vector_similarities.get(dream_id, 0.0)

            total_score = alpha * lex_01 + (1.0 - alpha) * sim_01
            total_score = alpha * lex_01 + (1.0 - alpha) * sim_01

            # Prefer lexical snippet if present, otherwise fall back to vector snippet
            snippet = lexical_snippets.get(dream_id) or vector_snippets.get(dream_id, "")
            # Prefer lexical snippet if present, otherwise fall back to vector snippet
            snippet = lexical_snippets.get(dream_id) or vector_snippets.get(dream_id, "")

            results.append({
                "dream_id": dream_id,
                "hybrid_score": total_score,
                "snippet": snippet,
                "lex_score": lexical_raw_scores.get(dream_id, 0.0),
                "semantic_similarity": sim_01,
            })

            

        results.sort(key=lambda item: item["hybrid_score"], reverse=True)
        final_results["results"] = results[:top_k]
    
    except Exception as e:
        final_results["error"] = e

    return final_results



SEARCH_MODES = {
    "indexed": bm25_search_indexed,
    "full_scan": bm25_search_full_scan,
    "vector": vector_search,
    "hybrid": hybrid_search,
}


if __name__ == "__main__":
    p = SearchParams(query="test")
    print(p.enable_seqscan)
    