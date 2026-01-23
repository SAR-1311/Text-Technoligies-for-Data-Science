import google.genai as genai
import praw
reddit = praw.Reddit(
    client_id='MKu1HwTXIGSooUuXaOrzIQ',
    client_secret='sMSkoJf9JM_XON77U-ppAgpb4A-KiA',
    user_agent='reddit_fetcher:v1.0 (by u/Informal-Muffin5689)'
)

client = genai.Client(api_key="AIzaSyB5PizbavKkpBiIc-mpczvmKkKV2PgbFcg")


dreams_list = []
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

print(dreams_list)
# return {"dreams": dreams_list}
