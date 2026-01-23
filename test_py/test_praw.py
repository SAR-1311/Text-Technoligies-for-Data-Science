import praw
import os

# It is recommended to use environment variables for your credentials.
# For this test, we are using the placeholders you provided.
# You may need to replace them with your actual Reddit API credentials.
reddit = praw.Reddit(
    client_id='v5b2CYNg37amXniM43bNmQ',
    client_secret='cqVeL5VR-vENbiLAjnfC-xoRn45qaQ',
    user_agent="MyRedditSentimentApp/0.1 by noahcrampton"
)

print("Scraping top 5 posts from r/dreams:")

try:
    # Get the 5 hottest submissions from r/dreams
    for submission in reddit.subreddit("dreams").hot(limit=5):
        print("---")
        print(f"Title: {submission.title}")
        print(f"Score: {submission.score}")
        print(f"URL: {submission.url}")
        # If you want to print the post's content (selftext) for text posts:
        if not submission.is_self:
            print("This is a link post.")
        else:
            print("Content:\n" + submission.selftext[:200] + "...") # Print first 200 chars
except Exception as e:
    print(f"An error occurred: {e}")
    print("Please ensure your client_id and client_secret are correct and you have a valid user_agent.")
