from firebase_functions import https_fn
from firebase_admin import initialize_app
import google.genai as genai
import praw

initialize_app()

client = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")


@https_fn.on_call(region="europe-west4")
def get_dreams(req: https_fn.CallableRequest):
    """
    Scrapes the 3 most recent posts from the r/dreams subreddit.
    """

    reddit = praw.Reddit(
        client_id="n9pJBYrefEhUn3qkOD2oHQ",
        client_secret="Mi-PdkWlv561rA7l6IxhvE-dHw252w",
        user_agent="Firebase-PRAW-scraper by u/your_username"
    )

    dreams_list = []
    try:
        subreddit = reddit.subreddit("dreams")

        for submission in subreddit.hot(limit=3):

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
        # Callable functions must return JSON-serialisable dicts
        return {"error": f"An error occurred: {e}"}
