# HAVENT INTEGRATED WITH THE ACTUAL DB YET BUT THIS WORKS ON MY LOCAL DEVICE

from firebase_admin import firestore


from typing import Callable
import requests
import time
import os
from datetime import datetime
from db_utils import DBManager


db = firestore.client()



def time2timestr(timestamp):
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')



def fetch_new_posts(subreddit='dreams', limit=200, after_timestamp=None, inject_score_function: Callable=lambda x: True, inject_filter_function: Callable=lambda x: True):
    """
    `inject_score_function`: a function that takes post text as input and returns a score or flag, so we can score or filter (nsfw for example)
    posts during scraping (with like an llm or anything else) cause theres some wierd shit
    
    `inject_filter_function`: filters posts based on the post_data dictionary, return True to keep, False to skip
    """
    
    url = f"https://www.reddit.com/r/{subreddit}/new.json"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    params = {
        'limit': limit
    }
    
    try:
        response = requests.get(url, headers=headers, params=params)
        response.raise_for_status()
        data = response.json()
        
        posts = []
        for child in data['data']['children']:
            post = child['data']
            
            # skip posts older than after_timestamp (to filter new posts)
            if after_timestamp and post.get('created_utc', 0) <= after_timestamp:
                continue
            
            # skip empty
            txt = post.get('selftext', '').strip()
            if txt == '[removed]' or txt == '[deleted]':
                continue
            
            title = post.get('title', '').strip()
            txt = f"TITLE: {title}\n\nBODY: {txt}" if title else txt
            
            injected_score = inject_score_function(txt)
            
            post_data = {
                'id': post.get('id'),
                'title': post.get('title'),
                'text': txt,
                'subreddit': subreddit,
                'date': datetime.fromtimestamp(post.get('created_utc', 0)).strftime('%Y-%m-%d %H:%M:%S'),
                'score': post.get('score'),
                'author': post.get('author'),
                'num_comments': post.get('num_comments'),
                'url': f"https://reddit.com{post.get('permalink', '')}",
                'created_utc': post.get('created_utc'),
                'injected_score': injected_score
            }
            
            if inject_filter_function(post_data):
                posts.append(post_data)
        
        return posts
    
    except Exception as e:
        print(f"Error fetching posts: {e}")
        return []


def save_posts_to_db(posts, db_manager):
    saved_count = 0
    for post in posts:
        db_manager.add_entry(
            username=post['author'],
            dream=post['text'],
            timestamp=post['date'],
            # , injected_score=post['injected_score']
            # , subreddit=post['subreddit']
        )
        saved_count += 1
    
    return saved_count



def live_scrape(subreddit='dreams', interval=300, timestamp_file='last_timestamp.txt', 
                inject_score_function: Callable=lambda x: True, inject_filter_function: Callable=lambda x: True):
    """
    `inject_score_function`: a function that takes post text as input and returns a score or flag, so we can score or filter (nsfw for example)
    posts during scraping (with like an llm or anything else) cause theres some wierd shit
    
    `inject_filter_function`: filters posts based on the post_data dictionary, return True to keep, False to skip
    """
    
    
    # load prev timestamp of newest post
    last_timestamp = None
    if os.path.exists(timestamp_file):
        print(f"Loading last timestamp from {timestamp_file}")
        with open(timestamp_file, 'r') as f:
            last_timestamp = float(f.read().strip())
        print(f"Resuming from {time2timestr(last_timestamp)}")
    else:
        print("Starting new live scrape...")
    
    db_manager = DBManager("test_db.db")
    total_saved = 0
    
    print(f"Starting live scrape of r/{subreddit} @ every {interval} seconds, ctrl c to stop\n")
    
    try:
        while True:
            print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] getting new posts...", end='')
            
            posts = fetch_new_posts(subreddit, limit=200, after_timestamp=last_timestamp, inject_score_function=inject_score_function)
            
            if posts:
                # save
                saved_count = save_posts_to_db(posts, db_manager)
                total_saved += saved_count

                
                
                # update last timestamp
                last_timestamp = max(post['created_utc'] for post in posts)
                
                print(f"Found {len(posts)} new posts, saved {saved_count}\n")

                # db.collection("temp").document("temp").set({
                #     "timestamp": 
                # })
                
                
                with open(timestamp_file, 'w') as f:
                    f.write(str(last_timestamp))
            else:
                print("Found none.")
                
            print(f"Total saved this session: {total_saved}")
            print(f"Updated timestamp to: {last_timestamp}: {time2timestr(last_timestamp)}")
            print(f"Waiting {interval}s...\n")
            time.sleep(interval)
            
    except KeyboardInterrupt:
        print("\n\nscrape stopped")
        
    finally:
        db_manager.close()
        print(f"Total saved this session: {total_saved}")


if __name__ == "__main__":
    live_scrape(subreddit='dreams', interval=180)