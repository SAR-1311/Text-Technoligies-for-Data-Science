from firebase_functions import https_fn, scheduler_fn, logger
from firebase_admin import initialize_app, firestore, credentials
import google.genai as genai
from google.genai import types

import os
import json
import uuid

from bm25_ctx import bm25_search_indexed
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
        embeds = embed_txt(txt)
        return https_fn.Response(f"text={txt},embed_dim={len(embeds)}\n db={p}\n{embeds}")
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
#def archive_scrape(event):
@https_fn.on_request(region="europe-west3")
def archive_dreams_to_buffer(req: https_fn.Request):
    try:
        db = get_firestore_db()
        scraper_live_data_ref = db.collection("scraper_data").document("archive_data")
        scraper_live_data_doc_dict = scraper_live_data_ref.get().to_dict()

        earliest = scraper_live_data_doc_dict.get("earliest").timestamp()
        total_scraped = scraper_live_data_doc_dict.get("total_scraped")

        posts, new_earliest = fetch_old_posts(
            subreddit="dreams",
            start_before=earliest,
            max_posts=100,
        )

        if not posts:
            return https_fn.Response(f"No new posts")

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
        return https_fn.Response(f"Error: {e}")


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

##################
# then write to db from firestore etc
#@scheduler_fn.on_schedule(schedule="every 5 minutes")
def firestore_buffer_to_db(event):
    BATCH_SIZE = 100
    docs = (
        db.collection("dreams_buffer")
        .where("uploaded", "==", False)
        .limit(BATCH_SIZE)
        .stream()
    )

    docs = list(docs)

    if not docs:
        return

    with db_cursor() as cur:
        for doc in docs:
            data = doc.to_dict()
            try:
                embedding = embed(data["content"])
                cur.execute("""
                    INSERT INTO dreamscape (
                        dream_id,
                        title,
                        body,
                        content,
                        author,
                        score,
                        created_at,
                        nsfw,
                        embedding,
                        content_length,
                        metadata
                    )
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (dream_id) DO NOTHING;
                """, (
                    data["id"],
                    data.get("title"),
                    data.get("body"),
                    data["content"],
                    data.get("author"),
                    data.get("score"),
                    datetime.fromtimestamp(data["created_utc"], tz=timezone.utc),
                    data.get("over_18", False),
                    embedding,
                    len(data["content"]),
                    {
                        "subreddit": data.get("subreddit"),
                        "url": data.get("url"),
                        "num_comments": data.get("num_comments"),
                    }
                ))

                doc.reference.update({"uploaded": True})

            except Exception as e:
                pass

    conn.commit()


#@scheduler_fn.on_schedule(schedule="every 10 minutes")
def firestore_clean(event):
    docs = (
        db.collection("dreams_posts")
        .where("uploaded", "==", True)
        .limit(250)
        .stream()
    )

    docs = list(docs)

    if not docs:
        return

    batch = db.batch()

    for doc in docs:
        batch.delete(doc.reference)

    batch.commit()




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


def similarity_search():
    pass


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