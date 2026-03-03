import datetime
import uuid

from firebase_functions import https_fn, scheduler_fn
from datetime import datetime, timezone
from time import time


from core.dream import Dream
from core.llm import analyse_dream_text, embed_dreams, embed_txt
from core.reddit import fetch_old_dreams
from core.search import SEARCH_MODES, SearchParams
from core.sql import add_dreams_to_sql, delete_dream_from_sql
from core.utils import time2timestr
from core.db_utils import db_cursor
from core.firebase import FirebaseDB


# Secrets required for database access
_DB_SECRETS = [
    "INSTANCE_CONNECTION_NAME",
    "DB_USER",
    "DB_PASS",
    "DB_NAME",
]

# Secrets required for Gemini LLM access
_GEMINI_SECRETS = ["GEMINI_API_KEY"]

# All secrets combined
_ALL_SECRETS = _DB_SECRETS + _GEMINI_SECRETS


def add_dream_pipeline(dreams: list[Dream]):

    if not dreams:
        return

    # Embed the dream texts
    embeddings = embed_dreams(dreams)

    # Attach the embeddings to the dream objects
    for dream, embedding in zip(dreams, embeddings):
        dream.add_embedding(embedding)

    # Insert the dreams into the database
    add_dreams_to_sql(dreams)


# ---------------------------------------------------------------------
# Reddit scraper endpoints
# ---------------------------------------------------------------------

@https_fn.on_request(region="europe-west3", memory=1024, timeout_sec=30, secrets=_ALL_SECRETS)
def get_newest_dreams_http(req: https_fn.Request):

    p = ""
    t0 = time()

    # Get the earliest timestamp from firestore
    try:
        earliest = FirebaseDB.get_doc_earliest()
        p += f"earliest got: {earliest} @ {time() - t0}s | "
    except Exception as e:
        p += f"error getting earliest @ {time() - t0} {e}s | "

    # Fetch old posts from Reddit
    try:
        t1 = time()
        dreams, new_earliest = fetch_old_dreams(start_before=earliest)
        p += f"dreams got @ {time() - t1}s | "
    except Exception as e:
        p += f"error fetching dr @ {time() - t1}s {e} |"

    # Run the dreams through the pipeline
    try:
        t2 = time()
        add_dream_pipeline(dreams)
        p += f"added to db @ {time() - t2}s | "
    except Exception as e:
        p += f"error writing to db @ {time() - t2}s {e} |"

    # Update the earliest timestamp and total scraped in firestore
    try:
        t3 = time()
        FirebaseDB.get_scraper_data().document("archive_data").set({
            "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
            "total_scraped": FirebaseDB.get_total_scraped() + len(dreams)
        })
        p += f"meta data set @ {time() - t3}s |"
    except Exception as e:
        p += f"error writing meta data @ {time() - t3}s {e}|"

    # Return the result summary
    try:
        return https_fn.Response(f"{p} | added {len(dreams)} new dreams, earliest: {new_earliest} ({time2timestr(new_earliest)})")
    except Exception as e:
        p += f"error return {e}"
        return https_fn.Response(f"err: {p}")


@scheduler_fn.on_schedule(schedule="every 3 minutes", region="europe-west3", timeout_sec=30, memory=1024, secrets=_ALL_SECRETS)
def get_newest_dreams(event):

    # Get the earliest timestamp
    earliest = FirebaseDB.get_doc_earliest()

    # Fetch dreams from Reddit
    dreams, new_earliest = fetch_old_dreams(start_before=earliest)

    # Run through the pipeline
    add_dream_pipeline(dreams)

    # Update the firestore metadata
    FirebaseDB.get_scraper_data().document("archive_data").set({
        "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
        "total_scraped": FirebaseDB.get_total_scraped() + len(dreams)
    })


# ---------------------------------------------------------------------
# Dream CRUD endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3", secrets=_ALL_SECRETS)
def add_dream(req: https_fn.CallableRequest):

    # Get the request data
    data = req.data or {}
    text = str(data.get("text", data.get("content", ""))).strip()
    title = str(data.get("title", "")).strip()

    # Ensure text is provided
    if not text:
        return {"error": "text is required and cannot be empty."}

    # Build the content string
    content = f"{title}\n\n{text}" if title else text

    # Generate a unique dream id
    dream_id = str(uuid.uuid4())

    # Create the dream object
    dream = Dream(
        dream_id=dream_id,
        title=title,
        body=text,
        content=content,
        subreddit="user",
        created_utc=int(datetime.now(tz=timezone.utc).timestamp()),
        date=datetime.now(tz=timezone.utc),
        score=0,
        author="user",
        num_comments=0,
        url="",
        over_18=False,
    )

    # Run through the pipeline (embed + insert)
    try:
        add_dream_pipeline([dream])
        return {"success": True, "dream_id": dream_id, "message": "Dream added."}
    except Exception as e:
        return {"error": f"Failed to add dream: {e}"}


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS)
def get_dream(req: https_fn.CallableRequest):

    # Get the dream id from the request
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()

    # Ensure dream_id is provided
    if not dream_id:
        return {"error": "dream_id is required."}

    # Fetch the dream from the database
    try:
        with db_cursor() as cur:

            cur.execute(
                "SELECT dream_id, title, content FROM dreamscape WHERE dream_id = %s;",
                (dream_id,)
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "Dream not found."}

            return {
                "dream_id": str(row[0]),
                "title": row[1] or "",
                "text": row[2] or "",
            }
    except Exception as e:
        return {"error": f"Failed to get dream: {e}"}


@https_fn.on_call(region="europe-west3", secrets=_ALL_SECRETS)
def update_dream(req: https_fn.CallableRequest):

    # Get the request data
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()
    text = str(data.get("text", "")).strip()

    # Ensure dream_id is provided
    if not dream_id:
        return {"error": "dream_id is required."}

    # Ensure text is provided
    if not text:
        return {"error": "text is required."}

    try:
        # Re-embed the updated text
        embedding = embed_txt(text)
        embedding_str = "[" + ",".join(map(str, embedding)) + "]"

        # Update the dream in the database
        with db_cursor() as cur:

            cur.execute(
                """UPDATE dreamscape
                   SET content = %s, body = %s, embedding = %s::vector
                   WHERE dream_id = %s;""",
                (text, text, embedding_str, dream_id)
            )

            if cur.rowcount == 0:
                return {"error": "Dream not found."}

            return {"success": True, "dream_id": dream_id, "message": "Dream updated."}

    except Exception as e:
        return {"error": f"Failed to update dream: {e}"}


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS)
def delete_dream(req: https_fn.CallableRequest):

    # Get the dream id from the request
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()

    # Ensure dream_id is provided
    if not dream_id:
        return {"error": "dream_id is required."}

    # Delete the dream from the database
    try:
        delete_dream_from_sql(dream_id)
        return {"success": True, "dream_id": dream_id, "message": "Dream deleted."}
    except ValueError as e:
        return {"error": str(e)}
    except Exception as e:
        return {"error": f"Failed to delete dream: {e}"}


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS)
def random_dream(req: https_fn.CallableRequest):

    try:
        with db_cursor() as cur:

            cur.execute(
                "SELECT dream_id, title, content FROM dreamscape ORDER BY RANDOM() LIMIT 1;"
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "No dreams found."}

            content = row[2] or ""

            return {
                "dream_id": str(row[0]),
                "title": row[1] or "",
                "text": content,
                "snippet": _build_snippet(content),
            }
    except Exception as e:
        return {"error": f"Failed to get random dream: {e}"}


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS)
def list_dreams(req: https_fn.CallableRequest):

    # Get the pagination params
    data = req.data or {}
    limit = int(data.get("limit", 20))
    offset = int(data.get("offset", 0))

    # Validate the limit
    if limit < 1 or limit > 100:
        return {"error": "limit must be between 1 and 100."}

    # Validate the offset
    if offset < 0:
        return {"error": "offset must be non-negative."}

    try:
        with db_cursor() as cur:

            # Get the total count
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            total = cur.fetchone()[0]

            # Fetch the page of dreams
            cur.execute(
                "SELECT dream_id, title, content FROM dreamscape ORDER BY created_at DESC LIMIT %s OFFSET %s;",
                (limit, offset)
            )
            rows = cur.fetchall()

            # Build the response list
            dreams = []
            for row in rows:

                content = row[2] or ""

                dreams.append({
                    "dream_id": str(row[0]),
                    "title": row[1] or "",
                    "text": content,
                    "snippet": _build_snippet(content),
                })

            return {
                "dreams": dreams,
                "total": total,
                "limit": limit,
                "offset": offset,
            }
    except Exception as e:
        return {"error": f"Failed to list dreams: {e}"}


# ---------------------------------------------------------------------
# Search endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3", secrets=_ALL_SECRETS)
def search(req: https_fn.CallableRequest):

    # Get the search parameters from the request
    data = req.data or {}
    search_mode = data.get("mode", "indexed")

    # Validate the search mode
    if search_mode not in SEARCH_MODES:
        return {"error": f"Invalid search mode. Must be one of: {', '.join(SEARCH_MODES.keys())}"}

    # Get the query text
    query = str(data.get("query", "")).strip()

    if not query:
        if search_mode in {"vector", "hybrid"}:
            return {"error": "query is required for vector search modes."}
        return {"error": "query is required."}

    # Validate top_k
    top_k = int(data.get("top_k", 20))

    if top_k < 1 or top_k > 100:
        return {"error": "top_k must be between 1 and 100."}

    # Build the search params
    search_params = SearchParams(
        query=query,
        top_k=top_k,
        bm25_k1=float(data.get("k1", 1.5)),
        bm25_b=float(data.get("b", 0.75)),
        bm25_batch=int(data.get("batch_size", 1000)),
        drop_stopwords=data.get("drop_stopwords", True),
    )

    # Run the search
    search_fn = SEARCH_MODES[search_mode]

    try:
        return search_fn(search_params)
    except Exception as e:
        return {"error": f"Search failed: {e}"}


@https_fn.on_request(region="europe-west3", secrets=_ALL_SECRETS)
def search_http(req: https_fn.Request):

    # Get the search mode from query params
    search_mode = req.args.get("mode", "indexed")

    # Validate the search mode
    if search_mode not in SEARCH_MODES:
        return https_fn.Response(f"Invalid search mode. Must be one of: {', '.join(SEARCH_MODES.keys())}", status=400)

    # Get the query text
    query = req.args.get("query", "").strip()

    if not query:
        return https_fn.Response("query parameter is required.", status=400)

    # Build the search params
    search_params = SearchParams(
        query=query,
        top_k=int(req.args.get("top_k", 20)),
        bm25_k1=float(req.args.get("k1", 1.5)),
        bm25_b=float(req.args.get("b", 0.75)),
        bm25_batch=int(req.args.get("batch_size", 1000)),
        drop_stopwords=req.args.get("drop_stopwords", "true").lower() == "true",
    )

    # Run the search
    search_fn = SEARCH_MODES[search_mode]

    try:
        return search_fn(search_params)
    except Exception as e:
        return https_fn.Response(f"Search failed: {e}", status=500)


# ---------------------------------------------------------------------
# Dream analysis (Gemini)
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3", secrets=_ALL_SECRETS)
def analyse_dream(req: https_fn.CallableRequest):

    # Get the dream id from the request
    data = req.data or {}
    dream_id = str(data.get("id", data.get("dream_id", ""))).strip()

    # Ensure dream_id is provided
    if not dream_id:
        return {"error": "dream_id is required."}

    try:
        # Fetch the dream from the database
        with db_cursor() as cur:

            cur.execute(
                "SELECT title, content FROM dreamscape WHERE dream_id = %s;",
                (dream_id,)
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "Dream not found."}

            title = row[0] or ""
            content = (row[1] or "").strip()

            if not content:
                return {"error": "Dream text is empty."}

        # Run analysis with shared LLM helper
        analysis_text = analyse_dream_text(content, title=title)

        return {
            "dream_id": dream_id,
            "analysis": analysis_text,
            "disclaimer": "Note: This is a reflective interpretation for journaling/entertainment only. It is not medical or mental-health advice.",
        }
    except Exception as e:
        return {"error": f"Analysis failed: {e}"}


# ---------------------------------------------------------------------
# Dream count endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS)
def get_dream_count(req: https_fn.CallableRequest):

    try:
        # Check the firestore cache first
        count, lut = FirebaseDB.get_doc_db_count_cache()
        delta = datetime.now().timestamp() - lut

        # Return cached value if fresh enough
        if delta < 60:
            return {"count": count}

        # Fetch a fresh count from the database
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]

        # Update the cache
        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())

        return {"count": count}

    except Exception as e:
        return {"error": f"Failed to retrieve dream count: {e}"}


@https_fn.on_request(region="europe-west3", secrets=_DB_SECRETS)
def get_dream_count_http(req: https_fn.Request):

    p = ""

    try:
        t0 = time()
        count, lut = FirebaseDB.get_doc_db_count_cache()
        p += f"cache get success {count}, {lut} @ {time() - t0}s | "
    except Exception as e:
        p += f"err getting cache {e} | "

    delta = datetime.now().timestamp() - lut

    # Return cached value if fresh
    if delta < 60:
        return https_fn.Response(f"{p} count: {count}, no update: {delta}s")

    # Fetch fresh count
    try:
        t0 = time()
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
        p += f"success reading db {count} @ {time() - t0}s | "
    except Exception as e:
        p += f"err reading db {e} | "

    # Write to cache
    try:
        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())
        return https_fn.Response(f"{p} fs update success | count: {count}, update, {delta}s")
    except Exception as e:
        return https_fn.Response(f"{p} | {e} | fs bad update.")

@https_fn.on_call(region="europe-west3")
def find_related_dreams(req: https_fn.CallableRequest):
    """
    Find dreams semantically similar to a given dream using pgvector cosine distance.
    Call with: { "dream_id": "<uuid>", "top_k": 8 }
    Returns:   { "dream_id": "<uuid>", "results": [{ "dream_id", "similarity", "snippet" }] }
    """
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()
    top_k = int(data.get("top_k", 8))

    if not dream_id:
        return {"error": "dream_id is required."}
    if top_k < 1 or top_k > 50:
        return {"error": "top_k must be between 1 and 50."}

    try:
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT
                    d.dream_id::text,
                    1 - (d.embedding <=> root.embedding)  AS similarity,
                    LEFT(d.content, 200)                  AS snippet
                FROM dreamscape d
                CROSS JOIN (
                    SELECT embedding
                    FROM   dreamscape
                    WHERE  dream_id = %s
                    AND    embedding IS NOT NULL
                ) AS root
                WHERE d.dream_id != %s
                  AND d.embedding IS NOT NULL
                ORDER BY d.embedding <=> root.embedding
                LIMIT %s;
                """,
                (dream_id, dream_id, top_k),
            )
            rows = cur.fetchall()

        results = [
            {
                "dream_id": str(row[0]),
                "similarity": float(row[1]),
                "snippet": (row[2] or "") + ("…" if len(row[2] or "") >= 200 else ""),
            }
            for row in rows
        ]
        return {"dream_id": dream_id, "results": results}

    except Exception as e:
        return {"error": f"find_related_dreams failed: {e}"}


# The snippet builder (shared with endpoint responses)
def _build_snippet(text: str, max_length: int = 200) -> str:

    if len(text) <= max_length:
        return text

    return text[:max_length] + "…"
