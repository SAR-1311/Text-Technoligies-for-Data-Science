import datetime

from firebase_functions import https_fn, scheduler_fn, logger

from datetime import datetime, timezone
from functions_new.core.llm import get_dream_embeddings
from functions_new.core.paths import live_scrape_doc_path
from functions_new.core.reddit import fetch_old_dreams
from functions_new.core.sql import add_dreams_to_sql
from functions_new.core.utils import time2timestr




@https_fn.on_request(region="europe-west3")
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

        # Update the earliest timestamp and total scraped in firestore
        live_scrape_doc_path.set({
            "earliest": datetime.fromtimestamp(new_earliest, tz=timezone.utc),
            "total_scraped": live_data.get("total_scraped", 0) + len(dreams)
        })

        return https_fn.Response(f"Found {len(dreams)} new dreams, earliest: {new_earliest} ({time2timestr(new_earliest)})")
    except Exception as e:
        return https_fn.Response(f"Error: {e}")




def add_dream():
    pass


def delete_dream():
    pass


def get_dream_count():
    pass