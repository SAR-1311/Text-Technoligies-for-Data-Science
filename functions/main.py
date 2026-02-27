import datetime
import uuid
import json

from firebase_functions import https_fn, scheduler_fn, logger

from datetime import datetime, timezone
from time import time


from core.dream import Dream
from core.llm import embed_dreams
from core.reddit import fetch_old_dreams
from core.search import SEARCH_MODES, SearchParams
from core.sql import add_dreams_to_sql, delete_dream_from_sql
from core.utils import time2timestr
from core.db_utils import db_cursor, db_connection
from core.firebase import FirebaseDB


@https_fn.on_request(region="europe-west3")
def test_function(req: https_fn.Request) -> https_fn.Response:
    try:
        db = FirebaseDB.get_db()
        data = FirebaseDB.get_scraper_data()
        docref = FirebaseDB.get_live_data_doc_ref()
        docdict = FirebaseDB.get_live_data_doc_dict()
        time = FirebaseDB.get_doc_earliest()
        count = FirebaseDB.get_total_scraped()

        ds, _ = fetch_old_dreams()
        
        # FirebaseDB.get_scraper_data().document("live_data").set({
        #         "earliest": datetime.fromtimestamp(datetime.now().timestamp(), tz=timezone.utc),
        #         "total_scraped": 0
        #     })



        return https_fn.Response(f"{db} | {data}  | {docref} | {docdict} | {time} | {count} | {len(ds)}")
    except Exception as e:
        return https_fn.Response(f"error {e}")


def add_dream_pipeline(dreams: list[Dream]):
    if not dreams:
        return https_fn.Response(f"No new dreams")

    embeddings = embed_dreams(dreams)

    # Add the embeddings to the dreams
    for dream, embedding in zip(dreams, embeddings):
        dream.add_embedding(embedding)

    # Add the dreams to the SQL
    add_dreams_to_sql(dreams)


@https_fn.on_request(
    region="europe-west3",
    memory=1024,
    timeout_sec=30,
)
def get_newest_dreams_http(req: https_fn.Request):
    try:
        p = ""
        t0 = time()
        try:
            earliest = FirebaseDB.get_doc_earliest()
            p += f"earliest got: {earliest} @ {time() - t0}s | "
        except Exception as e:
            p += f"error getting earliest @ {time() - t0} {e}s | "
        
        # Get the old posts
        try:
            t1 = time()
            dreams, new_earliest = fetch_old_dreams(start_before=earliest)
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
            FirebaseDB.get_scraper_data().document("archive_data").set({
                "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
                "total_scraped": FirebaseDB.get_total_scraped() + len(dreams)
            })
            p += f"meta data set @ {time() - t3}s |"
        except Exception as e:
            p += f"error writing meta data @ {time() - t3}s {e}|"

            
        try:
            return https_fn.Response(f"{p} | added {len(dreams)} new dreams, earliest: {new_earliest} ({time2timestr(new_earliest)})")
        except Exception as e:
            p += f"error return {e}"
            return https_fn.Response(f"err: {p}")
    except Exception as e:
        return https_fn.Response(f"main err {e}")



@scheduler_fn.on_schedule(schedule="every 3 minutes", region="europe-west3", timeout_sec=30, memory=1024)
def get_newest_dreams(event):
    earliest = FirebaseDB.get_doc_earliest()
    dreams, new_earliest = fetch_old_dreams(start_before=earliest)
    add_dream_pipeline(dreams)
    FirebaseDB.get_scraper_data().document("archive_data").set({
        "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
        "total_scraped": FirebaseDB.get_total_scraped() + len(dreams)
    })

    return
 



@https_fn.on_request(region="europe-west3")
def add_dream(req: https_fn.CallableRequest):

    # Get the title, body, content, subreddit, created_utc, date, score, author, num_comments, url, over_18 from the request data
    data = req.data or {}
    title = data.get("title", "")
    body = data.get("body", "")
    content = data.get("content", "")
    subreddit = data.get("subreddit", "dreams")
    created_utc = data.get("created_utc", int(datetime.now(tz=timezone.utc).timestamp()))
    date = data.get("date", datetime.now(tz=timezone.utc))
    score = data.get("score", 0)
    author = data.get("author", "unknown")
    num_comments = data.get("num_comments", 0)
    url = data.get("url", "")
    over_18 = data.get("over_18", False)

    # Create a dream object
    dream = Dream(
        dream_id=str(uuid.uuid4()),
        title=title,
        body=body,
        content=content,
        subreddit=subreddit,
        created_utc=created_utc,
        date=date,
        score=score,
        author=author,
        num_comments=num_comments,
        url=url,
        over_18=over_18,
    )

    # Add the dream to the pipeline
    add_dream_pipeline([dream])


@https_fn.on_request(region="europe-west3")
def delete_dream(req: https_fn.CallableRequest):

    # Get the data from the request
    data = req.data or {}
    dream_id = data.get("dream_id", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    # Delete the dream from the sql
    delete_dream_from_sql(dream_id)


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
    


@https_fn.on_request(region="europe-west3")
def get_dream_count(req: https_fn.CallableRequest):
    """
    internal endpoint: returns {"count": number}
    """
    try:
        count, lut = FirebaseDB.get_doc_db_count_cache()

        deltaT = datetime.now().timestamp() - lut
        if (deltaT) < 60:
            return {"count": count}

        with db_cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            count = cur.fetchone()[0]

        FirebaseDB.set_doc_db_count_cache(count, datetime.now().timestamp())
        return {"count": count}

    except Exception as e:
        return {"error": f"Failed to retrieve dream count: {e}"}


@https_fn.on_request(region="europe-west3")
def search_http(req: https_fn.Request):

    # The mode we are to use
    search_mode = req.args.get("mode", "indexed")

    # If not in SEARCH_MODES
    if search_mode not in SEARCH_MODES:
        return https_fn.Response("wrong search mode arg")

    # Run the search function for the mode
    search_fn = SEARCH_MODES[search_mode]

    # Get the search params
    search_params = SearchParams(
        query=req.args.get("query", ""),
        top_k=int(req.args.get("top_k", 20)),
        batch_size=int(req.args.get("batch_size", 1000)),
        k1=float(req.args.get("k1", 1.5)),
        b=float(req.args.get("b", 0.75)),
        drop_stopwords=req.args.get("drop_stopwords", "true").lower() == "true",
    )

    # Pass in the query and other params
    return search_fn(search_params)


@https_fn.on_request(region="europe-west3")
def search(req: https_fn.CallableRequest):

    # The mode we are to use
    search_mode = req.args.get("mode", "indexed")

    # If not in SEARCH_MODES
    if search_mode not in SEARCH_MODES:
        return {"error": f"Invalid search mode. Must be one of: indexed, full_scan."}

    # Run the search function for the mode
    search_fn = SEARCH_MODES[search_mode]

    # Get the search params
    search_params = SearchParams(
        query=req.args.get("query", ""),
        top_k=int(req.args.get("top_k", 20)),
        batch_size=int(req.args.get("batch_size", 1000)),
        k1=float(req.args.get("k1", 1.5)),
        b=float(req.args.get("b", 0.75)),
        drop_stopwords=req.args.get("drop_stopwords", "true").lower() == "true",
    )

    # Pass in the query and other params
    return search_fn(search_params)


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
        conn = get_db_connection()
        cur = conn.cursor()
        try:
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            total = cur.fetchone()[0]

            cur.execute(
                "SELECT dream_id, text FROM dreamscape ORDER BY dream_id LIMIT %s OFFSET %s;",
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
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to list dreams: {e}"}