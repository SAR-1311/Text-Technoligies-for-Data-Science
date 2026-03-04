import datetime
import uuid

from firebase_functions import https_fn, scheduler_fn
from datetime import datetime, timezone
import google.genai as genai
from time import time
import os
import json

from core.dream import Dream
from core.llm import analyse_dream_text, embed_dreams, embed_txt
from core.reddit import fetch_old_dreams, SUBREDDIT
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


@https_fn.on_request(region="europe-west3", memory=1024)
def test_function(req: https_fn.Request):
    with db_cursor() as cur:
        cur.execute(f"SET enable_seqscan = {'on' if True else 'off'};")

    return https_fn.Response("done")


# ---------------------------------------------------------------------
# Reddit scraper endpoints
# ---------------------------------------------------------------------

@https_fn.on_request(region="europe-west3", memory=1024, timeout_sec=30, secrets=_ALL_SECRETS)
def get_newest_dreams_http(req: https_fn.Request):
    try:
        _subreddit = req.args.get("subreddit", SUBREDDIT)
        p = ""
        t0 = time()
        try:
            earliest_subr = FirebaseDB.get_doc_earliest(subreddit=_subreddit)
            p += f"earliest got r/{_subreddit}: {earliest_subr} @ {time() - t0}s | "
        except Exception as e:
            p += f"error getting earliest r/{_subreddit} @ {time() - t0} {e}s | "
        
        # Get the old posts
        try:
            t1 = time()
            dreams, new_earliest = fetch_old_dreams(start_before=earliest_subr, subreddit=_subreddit)
            p += f"dreams got @ {time() - t1}s | "
        except Exception as e:
            p += f"error fetching dr @ {time() - t1}s {e} |"
        
        # Add the dream to the pipeline
        try:
            t2 = time()
            add_dream_pipeline(dreams)
            p += f"added to db @ {time() - t2}s | "
        except Exception as e:
            p += f"error writing to db @ {time() - t2}s {e} |"

        # Update the earliest timestamp and total scraped in firestore
        try:
            t3 = time()
            FirebaseDB.get_scraper_data().document("archive_data").update({
                f"earliest_{_subreddit}": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
                "total_scraped": FirebaseDB.get_total_scraped() + len(dreams)
            })
            p += f"meta data set earliest_{_subreddit} @ {time() - t3}s |"
        except Exception as e:
            p += f"error writing meta data @ {time() - t3}s {e}|"

            
        try:
            return https_fn.Response(f"{p} | added {len(dreams)} new dreams, earliest: {new_earliest} ({time2timestr(new_earliest)})")
        except Exception as e:
            p += f"error return {e}"
            return https_fn.Response(f"err: {p}")
    except Exception as e:
        return https_fn.Response(f"main err {e}")


@scheduler_fn.on_schedule(schedule="every 10 minutes", region="europe-west3", timeout_sec=30, memory=1024, secrets=_ALL_SECRETS)
def get_newest_dreams(event):

    # Get the earliest timestamp
    earliest = FirebaseDB.get_doc_earliest(subreddit=SUBREDDIT)

    # Fetch dreams from Reddit
    dreams, new_earliest = fetch_old_dreams(start_before=earliest, subreddit=SUBREDDIT)

    # Run through the pipeline
    add_dream_pipeline(dreams)

    # Update the firestore metadata
    FirebaseDB.get_scraper_data().document("archive_data").update({
        f"earliest_{SUBREDDIT}": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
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


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS, timeout_sec=60)
def get_dream(req: https_fn.CallableRequest):
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()

    if not dream_id:
        return {"error": "dream_id is required."}

    try:
        with db_cursor() as cur:
            cur.execute(
                """
                SELECT
                    dream_id,
                    title,
                    COALESCE(content, body, '') AS text,
                    COALESCE(nsfw, FALSE) AS nsfw
                FROM dreamscape
                WHERE dream_id::text = %s
                """,
                (dream_id,),
            )
            row = cur.fetchone()

        if row is None:
            return {"error": f"Dream not found for id={dream_id}"}

        return {
            "dream_id": str(row[0]),
            "title": row[1] or "",
            "text": row[2] or "",
            "nsfw": bool(row[3]),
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

@https_fn.on_call(region="europe-west3")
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


@https_fn.on_request(region="europe-west3")
def get_dream_count_http(req: https_fn.Request):
    """
    HTTP endpoint returns run time information
    """
    p = ""
    try:
        t0 = time()
        count, lut = FirebaseDB.get_doc_db_count_cache() # load cached count and timestamp
        p += f"cache get success {count}, {lut} @ {time()-t0}s | "
    except Exception as e:
        p += f"err getting cache {e} | "

    deltaT = datetime.now().timestamp() - lut
    if (deltaT) < 60: # check if its within 1 min
        return https_fn.Response(f"{p} count: {count}, no update: {deltaT}s")

    try: # update val if more than 1min
        t0 = time()
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
        p += f"success reading db {count} @ {time()-t0}s | "
    except Exception as e:
        p += f"err reading db {e} | "
    
    try: # write to cache
        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())
        return https_fn.Response(f"{p} fs update success | count: {count}, update, {deltaT}s")
    except Exception as e:
        return https_fn.Response(f"{p} | {e} | fs bad update.")
    

# ---------------------------------------------------------------------
# Dream count endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3")
def get_dream_count(req: https_fn.CallableRequest):
    """
    internal endpoint: returns {"count": number}
    """
    try:
        count, lut = FirebaseDB.get_doc_db_count_cache() # try read from fs "cache"

        deltaT = datetime.now().timestamp() - lut
        if (deltaT) < 60:
            return {"count": count}

        with db_cursor() as cur: # update fs if outdated
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]

        # Update the cache
        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())

        return {"count": count}

    except Exception as e:
        return {"error": f"Failed to retrieve dream count: {e}"}


@https_fn.on_call(region="europe-west3")
def random_dream(req: https_fn.CallableRequest):

    try:
        with db_cursor() as cur:

            cur.execute(
                "SELECT dream_id, title, content, COALESCE(nsfw, FALSE) FROM dreamscape ORDER BY RANDOM() LIMIT 1;"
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
                "nsfw": bool(row[3]),
            }
    except Exception as e:
        return {"error": f"Failed to get random dream: {e}"}


@https_fn.on_call(region="europe-west3")
def list_dreams(req: https_fn.CallableRequest):
    """
    List dreams with pagination.
    Call with: { "limit": 20, "offset": 0 }
    """
    data = req.data or {}
    limit = int(data.get("limit", 20))
    offset = int(data.get("offset", 0))

    if limit < 1 or limit > 100:
        return {"error": "limit must be between 1 and 100."}
    if offset < 0:
        return {"error": "offset must be non-negative."}

    try:
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            total = cur.fetchone()[0]

            cur.execute(
                "SELECT dream_id, content, COALESCE(nsfw, FALSE) FROM dreamscape ORDER BY dream_id LIMIT %s OFFSET %s;",
                (limit, offset)
            )
            rows = cur.fetchall()

            dreams = []
            for row in rows:
                text = row[1] or ""
                dreams.append({
                    "dream_id": str(row[0]),
                    "text": text,
                    "snippet": (text[:200] + "…") if len(text) > 200 else text,
                    "nsfw": bool(row[2]),
                })

            return {
                "dreams": dreams,
                "total": total,
                "limit": limit,
                "offset": offset
            }
    except Exception as e:
        return {"error": f"Failed to list dreams: {e}"}


# ---------------------------------------------------------------------
# Search endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3", memory=1024, min_instances=1)
def search(req: https_fn.CallableRequest):
    data = req.data or {}
    search_params = SearchParams.wrappa(data)

    if not search_params.query:
        return {"error": "query is required and cannot be empty."}

    search_mode = search_params.mode
    if search_mode not in SEARCH_MODES:
        return {"error": f"Invalid search mode. Must be one of: {list(SEARCH_MODES.keys())}"}

    search_fn = SEARCH_MODES[search_mode]

    start_time = time()
    res_dict = search_fn(search_params)
    run_time = time() - start_time

    if "error" in res_dict and isinstance(res_dict["error"], Exception):
        res_dict["error"] = str(res_dict["error"])

    res_dict["runtime_seconds"] = run_time
    return res_dict


@https_fn.on_request(region="europe-west3", memory=1024)
def search_http(req: https_fn.Request):
    search_params = SearchParams.wrappa(req.args)

    if not search_params.query:
        return https_fn.Response("query is required", status=400)

    search_mode = search_params.mode
    if search_mode not in SEARCH_MODES:
        return https_fn.Response("wrong search mode arg", status=400)

    search_fn = SEARCH_MODES[search_mode]

    start_time = time()
    res_dict = search_fn(search_params)
    run_time = time() - start_time

    if "error" in res_dict and isinstance(res_dict["error"], Exception):
        res_dict["error"] = str(res_dict["error"])

    res_dict["runtime_seconds"] = run_time
    return res_dict



@https_fn.on_request(region="europe-west3", memory=1024)
def search_benchmark_http(req: https_fn.Request):
    search_params = SearchParams.wrappa(req.args)

    search_mode = search_params.mode
    if search_mode not in SEARCH_MODES:
        return https_fn.Response("wrong search mode arg")

    search_fn = SEARCH_MODES[search_mode]

    start_time = time()
    res_dict = search_fn(search_params)
    run_time = time() - start_time
    res_dict["runtime_seconds"] = run_time

    return res_dict

@https_fn.on_request(region="europe-west3", memory=1024)
def search_quality_evaluation(req: https_fn.Request):

    # 🔹 Define ground truth
    GROUND_TRUTH = {
        "ghost": ["1iqtlpd", "1ielqgg"],
        "cave": ["1iqtlpd"],
        "water": ["1abc123"]
    }

    search_mode = "bm25"
    search_fn = SEARCH_MODES[search_mode]

    # 🔹 Get ALL dream IDs from database
    all_dream_ids = get_all_dream_ids()   # implement this
    total_documents = len(all_dream_ids)

    precision_list = []
    recall_list = []
    mrr_list = []
    accuracy_list = []
    f1_list = []

    K = 5  # Precision@5

    for query, relevant_ids in GROUND_TRUTH.items():

        params = SearchParams(query=query, mode=search_mode)
        results = search_fn(params)

        retrieved_ids = [r["id"] for r in results.get("results", [])][:K]

        # 🔹 Compute confusion matrix components
        TP = len(set(retrieved_ids) & set(relevant_ids))
        FP = len(set(retrieved_ids) - set(relevant_ids))
        FN = len(set(relevant_ids) - set(retrieved_ids))
        TN = total_documents - (TP + FP + FN)

        # 🔹 Precision
        precision = TP / (TP + FP) if (TP + FP) > 0 else 0
        precision_list.append(precision)

        # 🔹 Recall
        recall = TP / (TP + FN) if (TP + FN) > 0 else 0
        recall_list.append(recall)

        # 🔹 Accuracy
        accuracy = (TP + TN) / total_documents if total_documents > 0 else 0
        accuracy_list.append(accuracy)

        # 🔹 F1 Score
        if precision + recall > 0:
            f1 = 2 * (precision * recall) / (precision + recall)
        else:
            f1 = 0
        f1_list.append(f1)

        # 🔹 MRR
        rank = 0
        for i, doc_id in enumerate(retrieved_ids):
            if doc_id in relevant_ids:
                rank = i + 1
                break
        reciprocal_rank = 1 / rank if rank > 0 else 0
        mrr_list.append(reciprocal_rank)

    # 🔹 Average metrics
    avg_precision = sum(precision_list) / len(precision_list)
    avg_recall = sum(recall_list) / len(recall_list)
    avg_accuracy = sum(accuracy_list) / len(accuracy_list)
    avg_f1 = sum(f1_list) / len(f1_list)
    avg_mrr = sum(mrr_list) / len(mrr_list)

    return {
        "average_precision": avg_precision,
        "average_recall": avg_recall,
        "average_accuracy": avg_accuracy,
        "average_f1_score": avg_f1,
        "mean_reciprocal_rank": avg_mrr,
        "total_documents": total_documents
    }



# ---------------------------------------------------------------------
# Dream analysis (Gemini)
# ---------------------------------------------------------------------

@https_fn.on_call(
    region="europe-west3",
    secrets=[
        "GEMINI_API_KEY",
        "INSTANCE_CONNECTION_NAME",
        "DB_USER",
        "DB_PASS",
        "DB_NAME",
    ],
    memory=512,
    timeout_sec=60
)
def analyse_dream(req: https_fn.CallableRequest):
    """
    Callable:
      { "id": "<dream_id>" }

    Returns:
      { id, analysis, cached } OR { error }
    """

    data = req.data or {}
    dream_id = str(data.get("id") or data.get("dream_id") or "").strip()
    print(f"analyse_dream received id={dream_id}")
    if not dream_id:
        return {"error": "Dream id is required."}

    try:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            return {"error": "Gemini API key not configured."}

        client = genai.Client(api_key=api_key)

        with db_cursor() as cur:
            # Updated for new schema
            cur.execute(
                """
                SELECT dream_id, title, body, metadata
                FROM dreamscape
                WHERE dream_id = %s
                """,
                (dream_id,),
            )
            row = cur.fetchone()

            if not row:
                return {"error": f"Dream not found for id={dream_id}"}

            dream_id, title, body, metadata = row

            title = title or ""
            body = body or ""
            metadata = metadata or {}

            # Check cached analysis inside metadata JSONB
            cached_analysis = metadata.get("analysis")
            if cached_analysis and str(cached_analysis).strip():
                return {
                    "id": dream_id,
                    "analysis": cached_analysis,
                    "cached": True,
                }

            # Use content field logic
            dream_text = f"Title: {title}\n\nBody: {body}"

            prompt = f"""
You are a supportive psychology-informed assistant.

Analyze the dream below and provide:
1) Key themes and symbols
2) Possible emotions or stressors (non-diagnostic)
3) Three reflective questions
4) Gentle grounding advice
5) Two-line summary

Rules:
- No medical diagnosis
- Avoid certainty
- Be empathetic

Dream:
{dream_text}
""".strip()

            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=prompt,
            )

            analysis = (response.text or "").strip()
            if not analysis:
                analysis = "Unable to generate analysis."

            # Store analysis inside metadata JSONB
            metadata["analysis"] = analysis

            cur.execute(
                """
                UPDATE dreamscape
                SET metadata = %s
                WHERE dream_id = %s
                """,
                (json.dumps(metadata), dream_id),
            )

        return {
            "id": dream_id,
            "analysis": analysis,
            "cached": False,
        }

    except Exception as e:
        return {"error": f"Analysis failed: {str(e)}"}


# ---------------------------------------------------------------------
# Dream count endpoints
# ---------------------------------------------------------------------

@https_fn.on_call(region="europe-west3")
def get_dream_count(req: https_fn.CallableRequest):
    """
    internal endpoint: returns {"count": number}
    """
    try:
        count, lut = FirebaseDB.get_doc_db_count_cache() # try read from fs "cache"

        deltaT = datetime.now().timestamp() - lut
        if (deltaT) < 60:
            return {"count": count}

        with db_cursor() as cur: # update fs if outdated
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]

        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())
        return {"count": count}

    except Exception as e:
        return {"error": f"Failed to retrieve dream count: {e}"}



@https_fn.on_request(region="europe-west3")
def get_dream_count_http(req: https_fn.Request):
    """
    HTTP endpoint returns run time information
    """
    p = ""
    try:
        t0 = time()
        count, lut = FirebaseDB.get_doc_db_count_cache() # load cached count and timestamp
        p += f"cache get success {count}, {lut} @ {time()-t0}s | "
    except Exception as e:
        p += f"err getting cache {e} | "

    deltaT = datetime.now().timestamp() - lut
    if (deltaT) < 60: # check if its within 1 min
        return https_fn.Response(f"{p} count: {count}, no update: {deltaT}s")

    try: # update val if more than 1min
        t0 = time()
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
        p += f"success reading db {count} @ {time()-t0}s | "
    except Exception as e:
        p += f"err reading db {e} | "
    
    try: # write to cache
        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())
        return https_fn.Response(f"{p} fs update success | count: {count}, update, {deltaT}s")
    except Exception as e:
        return https_fn.Response(f"{p} | {e} | fs bad update.")


@https_fn.on_call(region="europe-west3")
def find_related_dreams(req: https_fn.CallableRequest):
    """
    Find dreams semantically similar to a given dream using pgvector cosine distance.
    Call with: { "dream_id": "<uuid>", "top_k": 8 }
    Returns: {
      "dream_id": "<uuid>",
      "root_text": "...",
      "root_nsfw": false,
      "results": [{ "dream_id", "similarity", "text", "snippet", "nsfw" }]
    }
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
                SELECT content, embedding, COALESCE(nsfw, FALSE)
                FROM dreamscape
                WHERE dream_id::text = %s
                """,
                (dream_id,),
            )
            root_row = cur.fetchone()

            if root_row is None:
                return {"error": f"Dream not found for id={dream_id}"}

            root_text = root_row[0] or ""
            root_embedding = root_row[1]
            root_nsfw = bool(root_row[2])

            if root_embedding is None:
                return {"error": "Dream has no embedding, cannot compute neighbours."}

            cur.execute(
                """
                SELECT
                    d.dream_id::text,
                    1 - (d.embedding <=> root.embedding) AS similarity,
                    d.content AS text,
                    COALESCE(d.nsfw, FALSE) AS nsfw
                FROM dreamscape d
                CROSS JOIN (
                    SELECT embedding
                    FROM dreamscape
                    WHERE dream_id::text = %s AND embedding IS NOT NULL
                ) AS root
                WHERE d.dream_id::text != %s AND d.embedding IS NOT NULL
                ORDER BY d.embedding <=> root.embedding
                LIMIT %s;
                """,
                (dream_id, dream_id, top_k),
            )
            rows = cur.fetchall()

        results = []
        for row in rows:
            text_value = row[2] or ""
            results.append(
                {
                    "dream_id": str(row[0]),
                    "similarity": float(row[1]),
                    "text": text_value,
                    "snippet": _build_snippet(text_value),
                    "nsfw": bool(row[3]),
                }
            )

        return {
            "dream_id": dream_id,
            "root_text": root_text,
            "root_nsfw": root_nsfw,
            "results": results,
        }

    except Exception as e:
        return {"error": f"find_related_dreams failed: {e}"}


# The snippet builder (shared with endpoint responses)
def _build_snippet(text: str, max_length: int = 200) -> str:

    if len(text) <= max_length:
        return text

    return text[:max_length] + "…"
