# HAVENT INTEGRATED WITH THE ACTUAL DB YET BUT THIS WORKS ON MY LOCAL DEVICE


from typing import Callable
import requests
import time
import os
from datetime import datetime
from db_utils import DBManager


def time2timestr(timestamp):
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')


def scrape_before(subreddit, start_before=None, max_posts=1000, cd=1,
                  inject_score_function: Callable=lambda x: True, inject_filter_function: Callable=lambda x: True):
    """
    `inject_score_function`: a function that takes post text as input and returns a score or flag, so we can score or filter (nsfw for example)
    posts during scraping (with like an llm or anything else) cause theres some wierd shit
    
    `inject_filter_function`: filters posts based on the post_data dictionary, return True to keep, False to skip
    """
    
    base_url = "https://api.pullpush.io/reddit/search/submission"
    
    all_posts = []
    before = start_before
    
    while len(all_posts) < max_posts:
        params = {
            'subreddit': subreddit,
            'size': 100,  
            'sort': 'desc',
            'sort_type': 'created_utc'
        }
        
        if before:
            params['before'] = before
        
        try:
            response = requests.get(base_url, params=params)
            response.raise_for_status()
            data = response.json()
            
            posts = data.get('data', [])
            
            if not posts:
                break
            
            for post in posts:
                if post['created_utc'] == before:
                    continue
                
                txt = post.get('selftext', '').strip()
                if txt == '[removed]' or txt == '[deleted]':
                    continue
                

                title = post.get('title', '').strip()
                txt = f"TITLE: {title}\n\nBODY: {txt}" if title else txt
                
                # so we can later add custom score like "nsfw" or smth from llms (theres a lot of weird shit)
                injected_score = inject_score_function(txt)
                
                post_data = {
                    'id': post.get('id'),
                    'title': post.get('title'),
                    'subreddit': subreddit,
                    'text': txt,
                    'date': datetime.fromtimestamp(post.get('created_utc', 0)).strftime('%Y-%m-%d %H:%M:%S'),
                    'score': post.get('score'),
                    'author': post.get('author'),
                    'num_comments': post.get('num_comments'),
                    'url': post.get('url'),
                    'injected_score': injected_score
                }
                
                # more filters such as based on length or wahtever
                if inject_filter_function(post_data):
                    all_posts.append(post_data)
            
            # keep going back
            before = posts[-1]['created_utc']
            
            print(f"Scraped {len(all_posts)} posts...")
            
            # delay
            time.sleep(cd)
            
            if len(all_posts) >= max_posts:
                break
                
        except Exception as e:
            print(f"Error: {e}")
            break
    
    return all_posts, before


def save_posts_to_db(posts, db_manager):
    for post in posts:
        db_manager.add_entry(
            username=post['author'],
            dream=post['text'],
            timestamp=post['date']
            # , injected_score=post['injected_score']
            #, subreddit=post['subreddit']
        )
        
        
def scrape_and_save(subreddit='dreams', before_txt="timestamp.txt",
                    inject_score_function: Callable=lambda x: True, inject_filter_function: Callable=lambda x: True):
    """
    `inject_score_function`: a function that takes post text as input and returns a score or flag, so we can score or filter (nsfw for example)
    posts during scraping (with like an llm or anything else) cause theres some wierd shit
    
    `inject_filter_function`: filters posts based on the post_data dictionary, return True to keep, False to skip
    """
    # load checkpoint if possible
    if os.path.exists(before_txt):
        print(f"Resuming from {before_txt}")
        with open(before_txt, 'r') as f:
            before, count = f.read().strip().split('\n')
            before = float(before)
    else:
        print(f"Starting new scrape")
        before = None
        count = 0
        with open(before_txt, 'w') as f:
            f.write('0\n0')
            
    db_manager = DBManager()
    total_scraped = int(count)
    start_c = total_scraped
    
    print(f"starting scrape from {before=} ({time2timestr(before) if before else 'Now'}), currently saved {total_scraped} posts, ctrl c to stop\n")
    
    while True:
        try:
            # scrape
            posts, before = scrape_before(subreddit, start_before=before, max_posts=500, inject_score_function=inject_score_function)
            if not posts:
                break
            # save
            save_posts_to_db(posts, db_manager)
            
            # logging
            total_scraped += len(posts)
            print(f"Total scraped and saved: {total_scraped}, last before: {before} = {time2timestr(before)}")

            with open(before_txt, 'w') as f:
                f.write(f"{before}\n{total_scraped}")
                
        except KeyboardInterrupt:
            print("\n\nscrape stopped")
            break
    
    
    db_manager.close()
    print(f"scrapped {total_scraped - start_c} new posts, total {total_scraped} posts")
    


# def save_to_json(posts, filename='dreams_posts.json'):
#     """
#     Save posts to a JSON file
#     """
#     with open(filename, 'w', encoding='utf-8') as f:
#         json.dump(posts, f, indent=2, ensure_ascii=False)
#     print(f"Saved {len(posts)} posts to {filename}")

# Example usage
if __name__ == "__main__":
    scrape_and_save(subreddit='dreams', before_txt="timestamp.txt")