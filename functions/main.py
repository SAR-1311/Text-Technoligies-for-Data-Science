from firebase_functions import https_fn
from firebase_admin import initialize_app
import google.genai as genai
import praw
import uuid
from bm25 import bm25_search_indexed, get_connection

initialize_app()

client = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")


@https_fn.on_call(region="europe-west4")
def analyse_dream(req: https_fn.CallableRequest):

    # Will provide the text of the dream
    data = req.data or {}
    text = str(data.get("text", ""))

    # Generate text
    response = client.models.generate_content(
        model="gemini-2.0-flash",
        contents=f"Psychoanalyse: {text}"
    )

    # Return the analysis
    return {
        "analysis": response.text,
    }

# @https_fn.on_call(region="europe-west4")
# def get_dreams(req: https_fn.CallableRequest):
#     """
#     Scrapes the 3 most recent posts from the r/dreams subreddit.
#     """
#
#     reddit = praw.Reddit(
#         client_id='MKu1HwTXIGSooUuXaOrzIQ',
#         client_secret='sMSkoJf9JM_XON77U-ppAgpb4A-KiA',
#         user_agent='reddit_fetcher:v1.0 (by u/Informal-Muffin5689)'
#     )
#
#     dreams_list = []
#     try:
#         subreddit = reddit.subreddit("dreams")
#
#         for submission in subreddit.hot(limit=1):
#
#             title = submission.title
#             selftext = submission.selftext
#
#             # Generate text
#             response = client.models.generate_content(
#                 model="gemini-2.0-flash",
#                 contents=f"Psychoanalyse: {selftext}"
#             )
#
#             dreams_list.append({
#                 "title": title,
#                 "selftext": selftext,
#                 "analysis": response.text,
#             })
#
#         return {"dreams": dreams_list}
#
#     except Exception as e:
#
#         print("Error occurred:", e)
#
#         # Callable functions must return JSON-serialisable dicts
#         return {"error": f"An error occurred: {e}"}


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def bm25_search(req: https_fn.CallableRequest):
    """
    Call with: { "query": "Eating cheese in london" }
    If omitted, uses the test query.
    """
    data = req.data or {}
    query = str(data.get("query", None))
    top_k = int(data.get("top_k", 20))

    # If either qu
    if not query or query.strip() == "":
        return {
            "error": "Query parameter is required and cannot be empty."
        }

    # If top k is less than 1 or greater than 100
    if top_k < 1 or top_k > 100:
        return {
            "error": "top_k parameter must be between 1 and 100."
        }

    conn = None
    try:
        conn = get_connection()
        payload = bm25_search_indexed(
            conn,
            query=query,
            table="dreamscape",
            top_k=top_k,
            drop_stopwords=True,
        )
        return payload
    finally:
        if conn is not None:
            conn.close()


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def add_dream(req: https_fn.CallableRequest):
    """
    Add a new dream to the database.
    Call with: { "text": "I dreamed about flying over mountains..." }
    The text_tokens column is auto-populated by the database trigger.
    """
    data = req.data or {}
    text = data.get("text", "")

    if not text or not text.strip():
        return {"error": "Text parameter is required and cannot be empty."}

    dream_id = str(uuid.uuid4())
    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            # Insert dream - the trigger will auto-populate text_tokens
            cur.execute(
                "INSERT INTO dreamscape (dream_id, text) VALUES (%s, %s);",
                (dream_id, text.strip())
            )
            conn.commit()
            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream added successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to add dream: {e}"}
    finally:
        if conn is not None:
            conn.close()


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def update_dream(req: https_fn.CallableRequest):
    """
    Update an existing dream's text.
    Call with: { "dream_id": "uuid-here", "text": "Updated dream text..." }
    The text_tokens column is auto-updated by the database trigger.
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")
    text = data.get("text", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    if not text or not text.strip():
        return {"error": "text parameter is required and cannot be empty."}

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            # Update dream - the trigger will auto-update text_tokens
            cur.execute(
                "UPDATE dreamscape SET text = %s WHERE dream_id = %s;",
                (text.strip(), dream_id.strip())
            )
            rows_affected = cur.rowcount
            conn.commit()

            if rows_affected == 0:
                return {"error": "Dream not found."}

            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream updated successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to update dream: {e}"}
    finally:
        if conn is not None:
            conn.close()


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def delete_dream(req: https_fn.CallableRequest):
    """
    Delete a dream from the database.
    Call with: { "dream_id": "uuid-here" }
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "DELETE FROM dreamscape WHERE dream_id = %s;",
                (dream_id.strip(),)
            )
            rows_affected = cur.rowcount
            conn.commit()

            if rows_affected == 0:
                return {"error": "Dream not found."}

            return {
                "success": True,
                "dream_id": dream_id,
                "message": "Dream deleted successfully."
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to delete dream: {e}"}
    finally:
        if conn is not None:
            conn.close()


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def get_dream(req: https_fn.CallableRequest):
    """
    Get a single dream by ID.
    Call with: { "dream_id": "uuid-here" }
    """
    data = req.data or {}
    dream_id = data.get("dream_id", "")

    if not dream_id or not dream_id.strip():
        return {"error": "dream_id parameter is required."}

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            cur.execute(
                "SELECT dream_id, text FROM dreamscape WHERE dream_id = %s;",
                (dream_id.strip(),)
            )
            row = cur.fetchone()

            if row is None:
                return {"error": "Dream not found."}

            return {
                "dream_id": str(row[0]),
                "text": row[1] or ""
            }
        finally:
            cur.close()
    except Exception as e:
        return {"error": f"Failed to get dream: {e}"}
    finally:
        if conn is not None:
            conn.close()


@https_fn.on_call(
    region="europe-west3",
    secrets=["INSTANCE_CONNECTION_NAME", "DB_USER", "DB_PASS", "DB_NAME"],
)
def list_dreams(req: https_fn.CallableRequest):
    """
    List dreams with pagination.
    Call with: { "limit": 20, "offset": 0 }
    """
    data = req.data or {}
    limit = int(data.get("limit", 20))
    offset = int(data.get("offset", 0))

    # Validate
    if limit < 1 or limit > 100:
        return {"error": "limit must be between 1 and 100."}
    if offset < 0:
        return {"error": "offset must be non-negative."}

    conn = None
    try:
        conn = get_connection()
        cur = conn.cursor()
        try:
            # Get total count
            cur.execute("SELECT COUNT(*) FROM dreamscape;")
            total = cur.fetchone()[0]

            # Get paginated results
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
    finally:
        if conn is not None:
            conn.close()
