from firebase_functions import https_fn, scheduler_fn, logger
from firebase_admin import initialize_app, firestore, credentials
import google.genai as genai
from google.genai import types

import os
import json
import time
import uuid

from bm25_ctx import bm25_search_indexed, vector_search, hybrid_search
from db_utils import db_cursor
from live_scrape import fetch_new_posts, fetch_old_posts, time2timestr
from datetime import datetime, timezone
import numpy as np
from numpy.linalg import norm

# cred = credentials.ApplicationDefault()
# app = initialize_app(cred)
# db = firestore.client()
cred = None
app = None
db = None
gemini_cl = None


def get_firestore_db():
    global cred, app, db
    if app is None or db is None:
        cred = credentials.ApplicationDefault()
        app = initialize_app(cred)
        db = firestore.client(database_id="default")
        return db
    else:
        return db

def get_gemini_client():
    global gemini_cl
    if gemini_cl is None:
        gemini_cl = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")
        return gemini_cl
    else:
        return gemini_cl

#################################################################
# TEST
#################################################################

@https_fn.on_request(region="europe-west3")
def test_function(req: https_fn.Request) -> https_fn.Response:
    try:
        db = get_firestore_db()
        txt = req.args.get("text")
        p = db.collection("scraper_data").document("archive_data").get().to_dict()
        t_l = txt.split("-")
        embeds = embed_batch(t_l)
        return https_fn.Response(f"embed_dim={len(embeds[0])}, total={len(embeds)}")
        #embeds = embed_txt(txt)
        #return https_fn.Response(f"text={txt},embed_dim={len(embeds)}\n db={p}\n{embeds}")
    except Exception as e:
        return https_fn.Response(f"error {e}")

#################
# scrape, goes into firestore first
################
#@scheduler_fn.on_schedule(schedule="every 3 minutes")
#def scrape_dreams_to_buffer(event: scheduler_fn.ScheduledEvent):
# @https_fn.on_request(region="europe-west3")
# def scrape_dreams_to_buffer(req: https_fn.Request):
#     #logger.info("scrape_dreams_to_buffer function was called.")
#     try:
#         db = get_firestore_db()
#         scraper_live_data_ref = db.collection("scraper_data").document("live_data")
#         scraper_live_data_doc_dict = scraper_live_data_ref.get().to_dict()

#         latest_timestamp = scraper_live_data_doc_dict.get("latest").timestamp()
#         total_scraped = scraper_live_data_doc_dict.get("total_scraped")

#         posts = fetch_new_posts(after_timestamp=latest_timestamp)

#         if not posts:
#             #print("No new posts")
#             return https_fn.Response(f"No new posts")

#         batch = db.batch()

#         for post in posts:
#             post_ref = db.collection("scraper_buffer").document(post["id"])
#             batch.set(post_ref, post)

#         new_timestamp = max(p["created_utc"] for p in posts)
#         firestore_ts = datetime.fromtimestamp(new_timestamp, tz=timezone.utc)
#         total_scraped += len(posts)
#         batch.set(scraper_live_data_ref, {"latest": firestore_ts, "total_scraped": total_scraped})

#         batch.commit()
#         return https_fn.Response(f"collected: {posts}")
#     except Exception as e:
#         #logger.error(f"ERROR: {e}")
#         return https_fn.Response(f"Error: {e}")



# its currently http for testing
#@scheduler_fn.on_schedule(schedule="every 3 minutes")
@https_fn.on_request(region="europe-west3")
def archive_dreams_to_buffer_http(req: https_fn.Request):
    p = ""
    try:
        db = get_firestore_db()
        scraper_live_data_ref = db.collection("scraper_data").document("archive_data")
        scraper_live_data_doc_dict = scraper_live_data_ref.get().to_dict()

        earliest = int(scraper_live_data_doc_dict.get("earliest").timestamp())
        total_scraped = scraper_live_data_doc_dict.get("total_scraped")

        buffer_size = firestore_get_buffer_size()
        p += f"{buffer_size}, {type(buffer_size)}\n\n|"

        if buffer_size > 1000:
            return https_fn.Response(f"no new posts fetched due to buffer size: {buffer_size}")
        p += f"buffer size ok\n\n"
        p += f"earliest {earliest}, type {type(earliest)}\n\n"
        posts, new_earliest = fetch_old_posts(
            subreddit="dreams",
            start_before=earliest,
            max_posts=100,
        )
        p += f"fetched ok {len(posts)} {new_earliest}\n"

        if not posts:
            return https_fn.Response(f"{p} No new posts")

        batch = db.batch()

        for post in posts:
            post_ref = db.collection("dreams_posts").document(post["id"])
            batch.set(post_ref, post)


        firestore_ts = datetime.fromtimestamp(new_earliest, tz=timezone.utc)
        total_scraped += len(posts)

        batch.set(scraper_live_data_ref, {"earliest": firestore_ts, "total_scraped": total_scraped})
        batch.commit()

        return https_fn.Response(f"collected: {posts}, New earliest: {new_earliest} ({time2timestr(new_earliest)}), total {total_scraped}")
    except Exception as e:
        return https_fn.Response(f"{p} Error: {e}")


@scheduler_fn.on_schedule(schedule="every 3 minutes", region="europe-west3")
def archive_dreams_to_buffer(event):
    try:
        db = get_firestore_db()
        scraper_live_data_ref = db.collection("scraper_data").document("archive_data")
        scraper_live_data_doc_dict = scraper_live_data_ref.get().to_dict()

        earliest = scraper_live_data_doc_dict.get("earliest").timestamp()
        total_scraped = scraper_live_data_doc_dict.get("total_scraped")

        buffer_size = firestore_get_buffer_size()

        if buffer_size > 1000:
            return https_fn.Response(f"no new posts fetched due to buffer size: {buffer_size}")


        posts, new_earliest = fetch_old_posts(
            subreddit="dreams",
            start_before=earliest,
            max_posts=100,
        )

        if not posts:
            return

        batch = db.batch()

        for post in posts:
            post_ref = db.collection("dreams_posts").document(post["id"])
            batch.set(post_ref, post)

        firestore_ts = datetime.fromtimestamp(new_earliest, tz=timezone.utc)
        total_scraped += len(posts)

        batch.set(scraper_live_data_ref, {"earliest": firestore_ts, "total_scraped": total_scraped})
        batch.commit()

        return 
    except Exception as e:
        return


def embed_txt(text: str):
    """embed and norm (according to google)"""
    client = get_gemini_client()
    result = client.models.embed_content(
        model="gemini-embedding-001",
        contents=text,
        config=types.EmbedContentConfig(output_dimensionality=768)
    )
    vec = np.array(result.embeddings[0].values, dtype=np.float32)
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    return vec.tolist()


def embed_batch(texts: list[str], batch_size:int=25):
    client = get_gemini_client()
    all_embeddings = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i:i + batch_size]

        result = client.models.embed_content(
            model="gemini-embedding-001",
            contents=batch,
            config=types.EmbedContentConfig(output_dimensionality=768)
        )

        for emb in result.embeddings:
            vec = np.array(emb.values, dtype=np.float32)
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            all_embeddings.append(vec.tolist())

    return all_embeddings

def to_pg_vec_str(embedding:list[float]) -> str:
    return "[" + ",".join(map(str, embedding)) + "]"


##################
# then write to db from firestore etc
@https_fn.on_request(region="europe-west3", memory=512)
def firestore_buffer_to_db_http(req: https_fn.Request):
    BATCH_SIZE = 90

    db = get_firestore_db()

    docs = (
        db.collection("dreams_posts")
        .where("uploaded", "==", False)
        .limit(BATCH_SIZE)
        .stream()
    )

    docs = list(docs)

    if not docs:
        return https_fn.Response("no docs to upload.")

    total_docs = len(docs)
    errors = []
    valid_docs = []
    contents_to_embed = []

    for doc in docs:
        try:
            data = doc.to_dict()
            content = data.get("content")

            if not content:
                doc.reference.update({"uploaded": True, "error": "empty"})
                continue

            valid_docs.append((doc, data))
            contents_to_embed.append(content)

        except Exception as e:
            errors.append(f"error retrieving doc {doc.id}: {e}")

    if not valid_docs:
        return https_fn.Response("no valid docs to process.")


    try:
        embeddings = embed_batch(contents_to_embed)
    except Exception as e:
        return https_fn.Response(f"embedding failed: {e}", status=500)


    db_inserts = []
    successful_doc_ids = []

    for (doc, data), embedding in zip(valid_docs, embeddings):
        try:
            db_inserts.append((
                data["id"],
                data.get("title"),
                data.get("body"),
                data.get("content"),
                data.get("author"),
                data.get("score"),
                datetime.fromtimestamp(data["created_utc"], tz=timezone.utc),
                data.get("over_18", False),
                to_pg_vec_str(embedding), 
                len(data.get("content")),
                json.dumps({
                    "subreddit": data.get("subreddit"),
                    "url": data.get("url"),
                    "num_comments": data.get("num_comments"),
                })
            ))
            successful_doc_ids.append(doc.id)
        except Exception as e:
            errors.append(f"error preparing doc {doc.id}: {e}")

    success = 0
    if db_inserts:
        try:
            with db_cursor() as cur:
                sql = """
                    INSERT INTO dreamscape (
                        dream_id, title, body, content, author, score, created_at,
                        nsfw, embedding, content_length, metadata
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s)
                    ON CONFLICT (dream_id) DO NOTHING;
                """
                cur.executemany(sql, db_inserts)
                success = cur.rowcount
        except Exception as e:
            return https_fn.Response(f"db transaction failed: {e}", status=500)

    if successful_doc_ids:
        firestore_batch = db.batch()
        for doc_id in successful_doc_ids:
            doc_ref = db.collection("dreams_posts").document(doc_id)
            firestore_batch.update(doc_ref, {"uploaded": True})
        firestore_batch.commit()

    return https_fn.Response(
        f"time: {time.time()}, "
        f"Attempted/Found: {total_docs}, "
        f"Content Valid: {len(valid_docs)}, "
        f"Insertions Success: {success}, "
        f"Errors: {len(errors)}\n"
        f"errors: {errors}"
    )



@scheduler_fn.on_schedule(schedule="every 3 minutes",region="europe-west3", memory=512)
def firestore_buffer_to_db(event):
    BATCH_SIZE = 90

    db = get_firestore_db()

    docs = (
        db.collection("dreams_posts")
        .where("uploaded", "==", False)
        .limit(BATCH_SIZE)
        .stream()
    )

    docs = list(docs)

    if not docs:
        return

    total_docs = len(docs)
    errors = []
    valid_docs = []
    contents_to_embed = []

    for doc in docs:
        try:
            data = doc.to_dict()
            content = data.get("content")

            if not content:
                doc.reference.update({"uploaded": True, "error": "empty"})
                continue

            valid_docs.append((doc, data))
            contents_to_embed.append(content)

        except Exception as e:
            errors.append(f"error retrieving doc {doc.id}: {e}")

    if not valid_docs:
        return


    try:
        embeddings = embed_batch(contents_to_embed)
    except Exception as e:
        raise RuntimeError(f"GEMINI ISSUE {e}")


    db_inserts = []
    successful_doc_ids = []

    for (doc, data), embedding in zip(valid_docs, embeddings):
        try:
            db_inserts.append((
                data["id"],
                data.get("title"),
                data.get("body"),
                data.get("content"),
                data.get("author"),
                data.get("score"),
                datetime.fromtimestamp(data["created_utc"], tz=timezone.utc),
                data.get("over_18", False),
                to_pg_vec_str(embedding), 
                len(data.get("content")),
                json.dumps({
                    "subreddit": data.get("subreddit"),
                    "url": data.get("url"),
                    "num_comments": data.get("num_comments"),
                })
            ))
            successful_doc_ids.append(doc.id)
        except Exception as e:
            errors.append(f"error preparing doc {doc.id}: {e}")

    success = 0
    if db_inserts:
        try:
            with db_cursor() as cur:
                sql = """
                    INSERT INTO dreamscape (
                        dream_id, title, body, content, author, score, created_at,
                        nsfw, embedding, content_length, metadata
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s)
                    ON CONFLICT (dream_id) DO NOTHING;
                """
                cur.executemany(sql, db_inserts)
                success = cur.rowcount
        except Exception as e:
            raise RuntimeError(f"DB INSERTION ISSUE{e}")

    if successful_doc_ids:
        firestore_batch = db.batch()
        for doc_id in successful_doc_ids:
            doc_ref = db.collection("dreams_posts").document(doc_id)
            firestore_batch.update(doc_ref, {"uploaded": True})
        firestore_batch.commit()


def firestore_get_buffer_size():
    db = get_firestore_db()
    collection_ref = db.collection("dreams_posts")
    count_query = collection_ref.count()
    result = count_query.get()
    count = result[0][0].value
    return int(count)


@https_fn.on_request(region="europe-west3")
def firestore_unuploaded_count_http(req: https_fn.Request):
    return https_fn.Response(f"Un-uploaded: {firestore_get_buffer_size()}")



@https_fn.on_request(region="europe-west3")
def firestore_clean_http(req: https_fn.Request):
    try:
        db = get_firestore_db()
        docs = (
            db.collection("dreams_posts")
            .where("uploaded", "==", True)
            .limit(320)
            .stream()
        )

        docs = list(docs)
        found_docs = len(docs)

        if not docs:
            return https_fn.Response(f"no un-uploaded docs found.")

        batch = db.batch()

        for doc in docs:
            batch.delete(doc.reference)

        changes = batch.commit()

        return https_fn.Response(f"found: {found_docs}, removed {len(changes)} uploaded docs from buffer.\n{changes}")

    except Exception as e:
        return https_fn.Response("Error: {e}")



@scheduler_fn.on_schedule(schedule="every 10 minutes",region="europe-west3")
def firestore_clean(event):
    try:
        db = get_firestore_db()
        docs = (
            db.collection("dreams_posts")
            .where("uploaded", "==", True)
            .limit(320)
            .stream()
        )

        docs = list(docs)
        found_docs = len(docs)

        if not docs:
            return

        batch = db.batch()

        for doc in docs:
            batch.delete(doc.reference)

        changes = batch.commit()

        return

    except Exception as e:
        raise RuntimeError(f"ERROR IN CLEANING: {e}")




#################################################################
# SEARCH
#################################################################

@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=512,
    max_instances=10,
    timeout_sec=30,
)
def bm25_search(req: https_fn.CallableRequest):
    """
    Call with: { "query": "flying over mountains", "top_k": 20 }
    """
    data = req.data or {}
    query = str(data.get("query", "")).strip()
    top_k = int(data.get("top_k", 20))

    if not query:
        return {"error": "Query parameter is required and cannot be empty."}

    if top_k < 1 or top_k > 100:
        return {"error": "top_k parameter must be between 1 and 100."}

    try:
        return bm25_search_indexed(
            query=query,
            table="dreamscape",
            top_k=top_k,
            drop_stopwords=True,
        )
    except Exception as e:
        return {"error": f"Search failed: {e}"}


@https_fn.on_request(region="europe-west3")
def bm25_search_http(req: https_fn.Request):
    """
    HTTP endpoint for BM25 (testing).
    """
    query = req.args.get("query", "")
    top_k = int(req.args.get("top_k", 20))

    try:
        return https_fn.Response(
            json.dumps(
                bm25_search_indexed(
                    query=query,
                    table="dreamscape",
                    top_k=top_k,
                    drop_stopwords=True,
                )
            ),
            mimetype="application/json",
        )
    except Exception as e:
        return https_fn.Response(f"Error: {e}")

@https_fn.on_request(region="europe-west3")
def vector_search(req: https_fn.Request):
    """
    HTTP endpoint for BM25 (testing).
    """
    query = req.args.get("query", "")
    top_k = int(req.args.get("top_k", 20))

    try:
        return https_fn.Response(
            json.dumps(
                vector_search(
                    query=query,
                    table="dreamscape",
                    top_k=top_k,
                    drop_stopwords=True,
                )
            ),
            mimetype="application/json",
        )
    except Exception as e:
        return https_fn.Response(f"Error: {e}")


def hybrid_search():
    pass


#################################################################
# STATS
#################################################################

@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def get_entries_count(req: https_fn.CallableRequest):
    try:
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
        return {"count": count}
    except Exception as e:
        return {"error": str(e)}


@https_fn.on_request(region="europe-west3")
def get_entries_count_http(req: https_fn.Request):
    """
    HTTP endpoint: returns {"count": number}
    """
    try:
        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
        return https_fn.Response(
            json.dumps({"count": count}),
            mimetype="application/json",
        )
    except Exception as e:
        return {"error": f"Failed to list dreams: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def random_dream(req: https_fn.CallableRequest):
    """
    Get a random dream from the database.
    Call with: {} (no parameters required)
    Returns: { "dream_id": "...", "text": "...", "snippet": "..." }
    """
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            # Use PostgreSQL's RANDOM() to get a random dream
            cur.execute(
                "SELECT dream_id, text FROM dreamscape ORDER BY RANDOM() LIMIT 1;"
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "No dreams found in database."}

            text = row[1] or ""
            return {
                "dream_id": str(row[0]),
                "text": text,
                "snippet": (text[:200] + "…") if len(text) > 200 else text
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get random dream: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
    memory=256,
    timeout_sec=30,
)
def get_dream_count(req: https_fn.CallableRequest):
    """
    Get the total count of dreams in the database.
    Call with: {} (no parameters required)
    Returns: { "count": <number> }
    """
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]
            return {"count": count}
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get dream count: {e}"}
@https_fn.on_call(
    region="europe-west4",
    secrets=[
        "GEMINI_API_KEY",
        "INSTANCE_CONNECTION_NAME",
        "DB_USER",
        "DB_PASS",
        "DB_NAME",
    ],
    memory=512,
    timeout_sec=60,
)
def analyse_dream(req: https_fn.CallableRequest):
    """
    Callable:
      Recommended call: { "id": "<dream_id>" }

    Backward-compatible: also accepts { "dream_id": "<dream_id>" }
    Returns:
      { id, analysis, cached } OR { error }
    """

    data = req.data or {}

    # ✅ accept both keys to avoid frontend mismatch bugs
    dream_id = str(data.get("id") or data.get("dream_id") or "").strip()

    if not dream_id:
        return {"error": "Dream id is required."}

    try:
        # ✅ Create Gemini client HERE (secrets are available during invocation)
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            return {"error": "Gemini API key not configured (missing GEMINI_API_KEY secret)."}

        client = genai.Client(api_key=api_key)

        with db_cursor() as cur:
            # 1) Load dream + cached analysis
            cur.execute(
                """
                SELECT id, title, text, analysis
                FROM dreamscape
                WHERE id = %s
                """,
                (dream_id,),
            )
            row = cur.fetchone()

            if not row:
                return {"error": f"Dream not found for id={dream_id}"}

            dream_id, title, text, cached_analysis = row

            # 2) Return cached analysis if exists
            if cached_analysis and str(cached_analysis).strip():
                return {
                    "id": dream_id,
                    "analysis": cached_analysis,
                    "cached": True,
                }

            title = title or ""
            text = text or ""

            # 3) Prompt Gemini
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

Dream title: {title}
Dream text: {text}
""".strip()

            response = client.models.generate_content(
                model="gemini-1.5-flash",
                contents=prompt,
            )

            analysis = (response.text or "").strip()
            if not analysis:
                analysis = "Unable to generate analysis."

            # 4) Cache analysis (your db_cursor context should commit on exit)
            cur.execute(
                """
                UPDATE dreamscape
                SET analysis = %s,
                    analysed_at = NOW()
                WHERE id = %s
                """,
                (analysis, dream_id),
            )

        return {
            "id": dream_id,
            "analysis": analysis,
            "cached": False,
        }

    except Exception as e:
        return {"error": f"Analysis failed: {str(e)}"}