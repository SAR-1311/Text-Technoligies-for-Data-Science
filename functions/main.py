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


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS, timeout_sec=120)
def get_dream(req: https_fn.CallableRequest):
    data = req.data or {}
    dream_id = str(data.get("dream_id", "")).strip()

    if not dream_id:
        return {"error": "dream_id is required."}

    try:
        with db_cursor() as cur:
            cur.execute( # sldufhosiudfhgsduf
                """
                SELECT dream_id, title, content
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


@https_fn.on_call(region="europe-west3", secrets=_DB_SECRETS, min_instances=1)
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
                "SELECT dream_id, content FROM dreamscape ORDER BY dream_id LIMIT %s OFFSET %s;",
                (limit, offset)
            )
            rows = cur.fetchall()

            dreams = []
            for row in rows:
                text = row[1] or ""
                dreams.append({
                    "dream_id": str(row[0]),
                    "text": text,
                    "snippet": (text[:200] + "…") if len(text) > 200 else text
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
    payload = req.data or {}
    raw_batch_size = payload.get("batch_size", payload.get("top_k", 20))
    raw_offset = payload.get("offset", 0)
    try:
        batch_size = int(raw_batch_size)
    except Exception:
        return {"error": "batch_size must be an integer between 1 and 100."}
    try:
        offset = int(raw_offset)
    except Exception:
        return {"error": "offset must be a non-negative integer."}
    if batch_size < 1 or batch_size > 100:
        return {"error": "batch_size must be between 1 and 100."}
    if offset < 0:
        return {"error": "offset must be non-negative."}

    search_params = SearchParams.wrappa(payload)

    search_mode = search_params.mode
    if search_mode not in SEARCH_MODES:
        return {"error": f"Invalid search mode. Must be one of: {SEARCH_MODES.keys()}"}

    
    search_fn = SEARCH_MODES[search_mode]
    
    start_time = time()
    res_dict = search_fn(search_params)
    run_time = time() - start_time
    res_dict["runtime_seconds"] = run_time

    return res_dict



@https_fn.on_request(region="europe-west3", memory=1024, min_instances=1)
def search_http(req: https_fn.Request):
    payload = req.args
    raw_batch_size = payload.get("batch_size", payload.get("top_k", 20))
    raw_offset = payload.get("offset", 0)
    try:
        batch_size = int(raw_batch_size)
    except Exception:
        return https_fn.Response("batch_size must be an integer between 1 and 100.", status=400)
    try:
        offset = int(raw_offset)
    except Exception:
        return https_fn.Response("offset must be a non-negative integer.", status=400)
    if batch_size < 1 or batch_size > 100:
        return https_fn.Response("batch_size must be between 1 and 100.", status=400)
    if offset < 0:
        return https_fn.Response("offset must be non-negative.", status=400)

    search_params = SearchParams.wrappa(payload)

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

    queries = [
        {"query_id":"q001","query":"ghost in house","type":"normal"},
        {"query_id":"q002","query":"being chased in dark street","type":"normal"},
        {"query_id":"q003","query":"falling from high place","type":"normal"},
        {"query_id":"q004","query":"teeth falling out dream","type":"normal"},
        {"query_id":"q005","query":"flying over city at night","type":"normal"},
        {"query_id":"q006","query":"drowning in deep water","type":"normal"},
        {"query_id":"q007","query":"lost in unknown city","type":"normal"},
        {"query_id":"q008","query":"seeing dead relative alive","type":"normal"},
        {"query_id":"q009","query":"late for exam dream","type":"normal"},
        {"query_id":"q010","query":"snake in bedroom","type":"normal"},

        {"query_id":"q021","query":"spirit presence indoors","type":"semantic_hard"},
        {"query_id":"q022","query":"trying to run but legs heavy","type":"semantic_hard"},
        {"query_id":"q023","query":"endless corridor with no exit","type":"semantic_hard"},
        {"query_id":"q024","query":"breathing underwater without fear","type":"semantic_hard"},
        {"query_id":"q025","query":"meeting someone who passed away","type":"semantic_hard"},

        {"query_id":"q031","query":"gost in my houze","type":"typo_noisy"},
        {"query_id":"q032","query":"drowing in woter","type":"typo_noisy"},
        {"query_id":"q033","query":"teath faling out","type":"typo_noisy"},
        {"query_id":"q034","query":"i am chesed by somone","type":"typo_noisy"},
        {"query_id":"q035","query":"canot scream in dream","type":"typo_noisy"},

        {"query_id":"q041","query":"qwerty asdf zxcv random dream test","type":"adversarial"},
        {"query_id":"q042","query":"very long random unrelated query about astronomy finance cooking football biology architecture dreams","type":"adversarial"},
        {"query_id":"q043","query":"梦 ghost вода sueño casa mixed language","type":"adversarial"},
        {"query_id":"q044","query":"!!!!! #### ??? dream ???","type":"adversarial"},
        {"query_id":"q045","query":"ghost ghost ghost ghost ghost ghost ghost","type":"adversarial"},

        {"query_id":"q051","query":"best machine learning framework 2026","type":"out_of_domain"},
        {"query_id":"q052","query":"football transfer news","type":"out_of_domain"},
        {"query_id":"q053","query":"pizza recipe with mushrooms","type":"out_of_domain"},
        {"query_id":"q054","query":"stock market prediction today","type":"out_of_domain"},
        {"query_id":"q055","query":"weather in london tomorrow","type":"out_of_domain"},
    ]

    results = {}

    for mode, search_fn in SEARCH_MODES.items():

        total_latency = 0
        total_queries = 0

        precision_list = []
        recall_list = []
        mrr_list = []

        for q in queries:

            query_text = q["query"]

            if query_text.strip() == "":
                continue

            params = SearchParams(query=query_text, mode=mode)

            start = time()
            res = search_fn(params)
            latency = time() - start

            total_latency += latency
            total_queries += 1

            docs = res.get("results", [])[:5]

            retrieved_ids = []
            for d in docs:
                if isinstance(d, dict):
                    retrieved_ids.append(d.get("dream_id") or d.get("id"))

            if len(retrieved_ids) == 0:
                precision_list.append(0)
                recall_list.append(0)
                mrr_list.append(0)
                continue

            relevant_retrieved = len(retrieved_ids)

            precision = relevant_retrieved / 5
            recall = relevant_retrieved / 5

            precision_list.append(precision)
            recall_list.append(recall)

            rank = 1
            reciprocal_rank = 1 / rank
            mrr_list.append(reciprocal_rank)

        avg_latency = total_latency / total_queries
        throughput = total_queries / total_latency

        avg_precision = sum(precision_list) / len(precision_list)
        avg_recall = sum(recall_list) / len(recall_list)
        avg_mrr = sum(mrr_list) / len(mrr_list)

        results[mode] = {
            "average_latency_seconds": round(avg_latency,3),
            "throughput_queries_per_second": round(throughput,2),
            "precision_at_5": round(avg_precision,3),
            "recall": round(avg_recall,3),
            "mean_reciprocal_rank": round(avg_mrr,3)
        }

    return results
#-----------
# evaluate_queries
#----------

@https_fn.on_request(region="europe-west3", memory=1024, timeout_sec=540)
def evaluate_search_queries(req: https_fn.Request):
    import os
    import json
    import time
    from urllib.parse import urlencode
    from urllib.request import urlopen
    from urllib.error import HTTPError, URLError

    try:
        # ---------- Config ----------
        search_http_base = "https://search-http-7erw6pbjoa-ey.a.run.app/"
        top_k = int(req.args.get("top_k", 10))
        runs = int(req.args.get("runs", 1))
        modes_arg = req.args.get("modes", "indexed,vector,hybrid")
        search_modes = [m.strip() for m in modes_arg.split(",") if m.strip()]

        max_queries = int(req.args.get("max_queries", 10))
        quick = req.args.get("quick", "true").lower() == "true"
        include_per_query = req.args.get("include_per_query", "false").lower() == "true"

        lex_k_vals = [25, 50, 100, 200]
        vec_k_vals = [25, 50, 100, 200]
        alpha_vals = [0.2, 0.4, 0.6, 0.8]

        # ---------- Load queries ----------
        this_dir = os.path.dirname(__file__)
        queries_path = os.path.join(this_dir, "eval", "queries.json")
        with open(queries_path, "r", encoding="utf-8") as f:
            query_items = json.load(f)

        if not isinstance(query_items, list):
            return https_fn.Response(
                json.dumps({"error": "queries.json must be a list"}),
                mimetype="application/json",
                status=500,
            )

        query_items = query_items[:max_queries]

        # ---------- Total docs ----------
        try:
            total_documents, _ = FirebaseDB.get_doc_db_count_cache()
            total_documents = int(total_documents or 0)
        except Exception:
            total_documents = 0

        per_query_rows = []
        error_rows = []

        def extract_ids(payload, k):
            if isinstance(payload, dict):
                arr = payload.get("results", [])
            elif isinstance(payload, list):
                arr = payload
            else:
                arr = []

            ids = []
            for r in arr:
                if not isinstance(r, dict):
                    continue
                doc_id = r.get("dream_id") or r.get("id")
                if doc_id is not None:
                    ids.append(str(doc_id))
            return ids[:k]

        def safe_mean(vals):
            return (sum(vals) / len(vals)) if vals else 0.0

        # ---------- Evaluation ----------
        for run_idx in range(runs):
            for mode in search_modes:
                if mode == "indexed":
                    configs = (
                        [{"lex_k": 50, "vec_k": None, "alpha": None}]
                        if quick
                        else [{"lex_k": v, "vec_k": None, "alpha": None} for v in lex_k_vals]
                    )
                elif mode == "vector":
                    configs = (
                        [{"lex_k": None, "vec_k": 50, "alpha": None}]
                        if quick
                        else [{"lex_k": None, "vec_k": v, "alpha": None} for v in vec_k_vals]
                    )
                elif mode in ["hybrid", "rrf", "rerank"]:
                    if quick:
                        configs = [{"lex_k": 50, "vec_k": 50, "alpha": a} for a in alpha_vals]
                    else:
                        configs = (
                            [{"lex_k": 50, "vec_k": 50, "alpha": a} for a in alpha_vals] +
                            [{"lex_k": 100, "vec_k": 100, "alpha": a} for a in alpha_vals]
                        )
                else:
                    configs = [{"lex_k": None, "vec_k": None, "alpha": None}]

                for cfg in configs:
                    for item in query_items:
                        query_id = item.get("query_id", "")
                        query = str(item.get("query", "")).strip()
                        qtype = item.get("type", "unknown")

                        if not query:
                            error_rows.append({
                                "run": run_idx + 1,
                                "mode": mode,
                                "query_id": query_id,
                                "error": "empty query in queries.json",
                            })
                            continue

                        labels = item.get("labels", [])
                        if isinstance(labels, list) and labels and isinstance(labels[0], dict):
                            relevant_ids = [
                                str(x.get("dream_id"))
                                for x in labels
                                if x.get("dream_id") and int(x.get("rel", 0)) >= 1
                            ]
                        else:
                            relevant_ids = [str(x) for x in item.get("relevant_ids", [])]

                        params = {
                            "query": query,
                            "mode": mode,
                            "top_k": top_k,
                        }
                        if cfg["alpha"] is not None:
                            params["alpha"] = cfg["alpha"]
                        if cfg["lex_k"] is not None:
                            params["lex_k"] = cfg["lex_k"]
                        if cfg["vec_k"] is not None:
                            params["vec_k"] = cfg["vec_k"]

                        url = search_http_base + "?" + urlencode(params)

                        try:
                            t0 = time.perf_counter()
                            response = urlopen(url, timeout=12)
                            raw = response.read().decode()
                            elapsed_ms = (time.perf_counter() - t0) * 1000.0
                            payload = json.loads(raw)
                        except HTTPError as e:
                            error_rows.append({
                                "run": run_idx + 1,
                                "mode": mode,
                                "query_id": query_id,
                                "query": query,
                                "lex_k": cfg["lex_k"],
                                "vec_k": cfg["vec_k"],
                                "alpha": cfg["alpha"],
                                "url": url,
                                "error": f"HTTPError {e.code}: {e.reason}",
                            })
                            continue
                        except URLError as e:
                            error_rows.append({
                                "run": run_idx + 1,
                                "mode": mode,
                                "query_id": query_id,
                                "query": query,
                                "lex_k": cfg["lex_k"],
                                "vec_k": cfg["vec_k"],
                                "alpha": cfg["alpha"],
                                "url": url,
                                "error": f"URLError: {e.reason}",
                            })
                            continue
                        except Exception as e:
                            error_rows.append({
                                "run": run_idx + 1,
                                "mode": mode,
                                "query_id": query_id,
                                "query": query,
                                "lex_k": cfg["lex_k"],
                                "vec_k": cfg["vec_k"],
                                "alpha": cfg["alpha"],
                                "url": url,
                                "error": str(e),
                            })
                            continue

                        retrieved_ids = extract_ids(payload, top_k)

                        tp = len(set(retrieved_ids) & set(relevant_ids))
                        fp = len(set(retrieved_ids) - set(relevant_ids))
                        fn = len(set(relevant_ids) - set(retrieved_ids))

                        if total_documents > 0:
                            tn = max(total_documents - (tp + fp + fn), 0)
                            accuracy = (tp + tn) / total_documents
                        else:
                            accuracy = 0.0

                        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
                        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
                        rank = next((i + 1 for i, d in enumerate(retrieved_ids) if d in relevant_ids), 0)
                        mrr = 1.0 / rank if rank > 0 else 0.0

                        embed_b = payload.get("time_embed") if isinstance(payload, dict) else None
                        lex_b = payload.get("time_lex") if isinstance(payload, dict) else None
                        vec_b = payload.get("time_vec") if isinstance(payload, dict) else None

                        total_b = None
                        if isinstance(payload, dict):
                            total_b = payload.get("time_total")
                            if total_b is None:
                                total_b = payload.get("runtime_seconds")
                        if total_b is None:
                            total_b = elapsed_ms / 1000.0

                        fusion_est_b = None
                        if (
                            embed_b is not None
                            and lex_b is not None
                            and vec_b is not None
                            and total_b is not None
                        ):
                            fusion_est_b = max(
                                0.0,
                                float(total_b) - float(embed_b) - float(lex_b) - float(vec_b),
                            )

                        per_query_rows.append({
                            "run": run_idx + 1,
                            "query_id": query_id,
                            "query": query,
                            "query_type": qtype,
                            "mode": mode,
                            "lex_k": cfg["lex_k"],
                            "vec_k": cfg["vec_k"],
                            "alpha": cfg["alpha"],
                            "top_k": top_k,
                            "relevant_ids": relevant_ids,
                            "retrieved_ids": retrieved_ids,
                            "tp": tp,
                            "fp": fp,
                            "fn": fn,
                            "precision": precision,
                            "recall": recall,
                            "accuracy": accuracy,
                            "mrr": mrr,
                            "runtime_ms": elapsed_ms,
                            "search_runtime_seconds_backend": payload.get("runtime_seconds") if isinstance(payload, dict) else None,
                            "time_embed_backend": embed_b,
                            "time_lex_backend": lex_b,
                            "time_vec_backend": vec_b,
                            "time_total_backend": total_b,
                            "time_fusion_estimated_backend": fusion_est_b,
                        })

        # ---------- Summary ----------
        summary = {}
        key_fields = ["mode", "lex_k", "vec_k", "alpha"]
        buckets = {}

        for row in per_query_rows:
            key = tuple(row.get(k) for k in key_fields)
            buckets.setdefault(key, []).append(row)

        for key, rows in buckets.items():
            mode, lex_k, vec_k, alpha = key
            runtimes = [r["runtime_ms"] for r in rows]
            precisions = [r["precision"] for r in rows]
            recalls = [r["recall"] for r in rows]
            accuracies = [r["accuracy"] for r in rows]
            mrrs = [r["mrr"] for r in rows]

            embed_times = [float(r["time_embed_backend"]) for r in rows if r.get("time_embed_backend") is not None]
            lex_times = [float(r["time_lex_backend"]) for r in rows if r.get("time_lex_backend") is not None]
            vec_times = [float(r["time_vec_backend"]) for r in rows if r.get("time_vec_backend") is not None]
            total_times = [float(r["time_total_backend"]) for r in rows if r.get("time_total_backend") is not None]
            fusion_est_times = [float(r["time_fusion_estimated_backend"]) for r in rows if r.get("time_fusion_estimated_backend") is not None]

            runtimes_sorted = sorted(runtimes)
            if runtimes_sorted:
                p95_idx = int(0.95 * (len(runtimes_sorted) - 1))
                p95 = runtimes_sorted[p95_idx]
                median = runtimes_sorted[len(runtimes_sorted) // 2]
            else:
                p95 = 0.0
                median = 0.0

            summary_key = f"{mode}|lex_k={lex_k}|vec_k={vec_k}|alpha={alpha}"
            summary[summary_key] = {
                "n_queries": len(rows),
                "avg_precision": round(safe_mean(precisions), 4),
                "avg_recall": round(safe_mean(recalls), 4),
                "avg_accuracy": round(safe_mean(accuracies), 4),
                "avg_mrr": round(safe_mean(mrrs), 4),
                "avg_runtime_ms": round(safe_mean(runtimes), 2),
                "median_runtime_ms": round(median, 2),
                "p95_runtime_ms": round(p95, 2),
                "avg_time_embed_backend_s": round(safe_mean(embed_times), 4),
                "avg_time_lex_backend_s": round(safe_mean(lex_times), 4),
                "avg_time_vec_backend_s": round(safe_mean(vec_times), 4),
                "avg_time_total_backend_s": round(safe_mean(total_times), 4),
                "avg_time_fusion_estimated_backend_s": round(safe_mean(fusion_est_times), 4),
            }

        out = {
            "config": {
                "top_k": top_k,
                "runs": runs,
                "modes": search_modes,
                "quick": quick,
                "max_queries": max_queries,
                "include_per_query": include_per_query,
                "query_file": "functions/eval/queries.json",
                "search_http_base": search_http_base,
                "alpha_vals_hybrid": alpha_vals,
            },
            "totals": {
                "evaluated_rows": len(per_query_rows),
                "error_rows": len(error_rows),
                "total_documents": total_documents,
            },
            "summary": summary,
            "errors": error_rows,
        }

        if include_per_query:
            out["per_query"] = per_query_rows

        return https_fn.Response(
            json.dumps(out, indent=2),
            mimetype="application/json",
        )

    except Exception as e:
        return https_fn.Response(
            json.dumps({"error": str(e)}),
            mimetype="application/json",
            status=500,
        )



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
                    1 - (d.embedding <=> root.embedding) AS similarity,
                    LEFT(d.content, 200) AS snippet
                FROM dreamscape d
                CROSS JOIN (
                    SELECT embedding FROM dreamscape
                    WHERE dream_id = %s AND embedding IS NOT NULL
                ) AS root
                WHERE d.dream_id != %s AND d.embedding IS NOT NULL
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


# The snippet builder (shared with endpoint responses)
def _build_snippet(text: str, max_length: int = 200) -> str:

    if len(text) <= max_length:
        return text

    return text[:max_length] + "…"
