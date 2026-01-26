from firebase_functions import https_fn
from firebase_admin import initialize_app
import google.genai as genai
import praw
from bm25 import bm25_search_full_scan, get_connection

initialize_app()

client = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")


@https_fn.on_call(region="europe-west4")
def get_dreams(req: https_fn.CallableRequest):
    """
    Scrapes the 3 most recent posts from the r/dreams subreddit.
    """

    reddit = praw.Reddit(
        client_id='MKu1HwTXIGSooUuXaOrzIQ',
        client_secret='sMSkoJf9JM_XON77U-ppAgpb4A-KiA',
        user_agent='reddit_fetcher:v1.0 (by u/Informal-Muffin5689)'
    )

    dreams_list = []
    try:
        subreddit = reddit.subreddit("dreams")

        for submission in subreddit.hot(limit=1):

            title = submission.title
            selftext = submission.selftext

            # Generate text
            response = client.models.generate_content(
                model="gemini-2.0-flash",
                contents=f"Psychoanalyse: {selftext}"
            )

            dreams_list.append({
                "title": title,
                "selftext": selftext,
                "analysis": response.text,
            })

        return {"dreams": dreams_list}

    except Exception as e:

        print("Error occurred:", e)

        # Callable functions must return JSON-serialisable dicts
        return {"error": f"An error occurred: {e}"}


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
        payload = bm25_search_full_scan(
            conn,
            query=query,
            table="dreamscape",
            top_k=top_k,
            batch_size=1000,
            drop_stopwords=True,
        )
        return payload
    finally:
        if conn is not None:
            conn.close()
