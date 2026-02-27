import firebase_admin
from firebase_admin import firestore
from firebase_functions import scheduler_fn
import requests
from datetime import datetime, timezone
import time


def time2timestr(timestamp):
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')


def fetch_new_posts(subreddit='dreams', after_timestamp=None, limit=100):
    url = f"https://www.reddit.com/r/{subreddit}/new.json"
    headers = {
        #'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        'User-Agent': 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36'
    }
    params = {"limit": limit}

    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    data = response.json()

    posts = []

    for child in data['data']['children']:
        post = child['data']

        if after_timestamp and post['created_utc'] <= after_timestamp:
            continue

        txt = post.get('selftext', '').strip()
        if txt in ('[removed]', '[deleted]'):
            continue

        title = post.get('title', '').strip()
        content = f"{title}\n\n{txt}"

        posts.append({
            "id": post['id'],
            "title": title,
            "body": txt,
            "content": content,
            'subreddit': subreddit,
            "author": post.get('author'),
            "score": post.get('score'),
            "num_comments": post.get('num_comments'),
            "url": f"https://reddit.com{post.get('permalink', '')}",
            "created_utc": post['created_utc'],
            "date": datetime.fromtimestamp(post['created_utc']),
            "over_18": post.get("over_18"),
            "uploaded": False
        })

    return posts


def fetch_old_posts(subreddit, start_before=None, max_posts=100, cd=1):
    base_url = "https://api.pullpush.io/reddit/search/submission"

    all_posts = []
    before = start_before

    while len(all_posts) < max_posts:
        params = {
            "subreddit": subreddit,
            "size": 100,
            "sort": "desc",
            "sort_type": "created_utc",
        }

        if before:
            params["before"] = before

        response = requests.get(base_url, params=params)
        response.raise_for_status()
        data = response.json()

        posts = data.get("data", [])
        if not posts:
            break

        for post in posts:
            created_utc = int(post["created_utc"])
            if created_utc == before:
                continue

            txt = post.get("selftext", "").strip()
            if txt in ("[removed]", "[deleted]"):
                continue

            title = post.get("title", "").strip()
            content = f"{title}\n\n{txt}"
            post_data = {
                "id": post.get("id"),
                "title": title,
                "body": txt,
                "content": content,
                "subreddit": subreddit,
                "created_utc": created_utc,
                "date": datetime.fromtimestamp(created_utc, tz=timezone.utc),
                "score": post.get("score"),
                "author": post.get("author"),
                "num_comments": post.get("num_comments"),
                "url": post.get("url"),
                "over_18": post.get("over_18"),
                "uploaded": False,
            }

            all_posts.append(post_data)

        before = posts[-1]["created_utc"] - 1
        time.sleep(cd)

    return all_posts, before



if __name__ == "__main__":
    print("asdadsa")
    print(fetch_old_posts("dreams", 1749599304.0))


