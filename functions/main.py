import datetime
import uuid

from firebase_functions import https_fn, scheduler_fn, logger

from datetime import datetime, timezone

from functions.core.dream import Dream
from functions.core.llm import get_dream_embeddings
from functions.core.paths import live_scrape_doc_path
from functions.core.reddit import fetch_old_dreams
from functions.core.search import SEARCH_MODES, SearchParams
from functions.core.sql import add_dreams_to_sql, delete_dream_from_sql
from functions.core.utils import time2timestr
from infra.upload_all_dreams import get_db_connection


def add_dream_pipeline(dreams: list[Dream]):

    # If there are no new posts return an error
    if not dreams:
        return https_fn.Response(f"No new dreams")

    # Get the embeddings per batch of dreams
    embeddings = get_dream_embeddings(dreams)

    # Add the embeddings to the dreams
    for dream, embedding in zip(dreams, embeddings):
        dream.embedding = embedding

    # Add the dreams to the SQL
    add_dreams_to_sql(dreams)


@https_fn.on_request(
    region="europe-west3",
    timeout=300,
)
def get_newest_dreams(req: https_fn.Request):
    try:

        # Get the live data from firestore
        live_data = live_scrape_doc_path.get().to_dict()

        # Get the earliest timestamp we have
        earliest = live_data.get("earliest").timestamp()

        # Get the old posts
        dreams, new_earliest = fetch_old_dreams(
            start_before=earliest,
            max_posts=100,
        )

        # Add the dream to the pipeline
        add_dream_pipeline(dreams)

        # Update the earliest timestamp and total scraped in firestore
        live_scrape_doc_path.set({
            "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
            "total_scraped": live_data.get("total_scraped", 0) + len(dreams)
        })

        return https_fn.Response(f"Found {len(dreams)} new dreams, earliest: {new_earliest} ({time2timestr(new_earliest)})")
    except Exception as e:
        return https_fn.Response(f"Error: {e}")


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
def get_dream_count(req: https_fn.CallableRequest):

    # Get the total_scraped from firestore
    live_data = live_scrape_doc_path.get().to_dict()
    total_scraped = live_data.get("total_scraped", 0)

    return total_scraped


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
        # query=req.args.get("query", ""),
        # top_k=int(req.args.get("top_k", 20)),
        # batch_size=int(req.args.get("batch_size", 1000)),
        # k1=float(req.args.get("k1", 1.5)),
        # b=float(req.args.get("b", 0.75)),
        # drop_stopwords=req.args.get("drop_stopwords", "true").lower() == "true",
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