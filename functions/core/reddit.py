import time
from datetime import datetime, timezone
import requests

try:
    from .dream import Dream
except ImportError:
    from dream import Dream


COOL_DOWN = 3
#SUBREDDIT = "dreams"
SUBREDDIT = "DreamInterpretation"

def fetch_old_dreams(start_before=None, max_posts=95, subreddit=SUBREDDIT) -> tuple[list[Dream], int | None]:

    # The url to get the reddit posts
    base_url = "https://api.pullpush.io/reddit/search/submission"

    # The dreams we are to upload
    before = start_before
    all_dreams: list[Dream] = []

    while len(all_dreams) < max_posts:
        # The params to get the reddit posts
        params = {
            "subreddit": subreddit,
            "size": 75,
            "sort": "desc",
            "sort_type": "created_utc",
        }

        # If we have provided a start_before timestamp, add it to the params
        if before:
            params["before"] = before
        
        print(params)

        # Get the reddit response data
        response = requests.get(base_url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()
    

        # If there is no dream data break
        response_data = data.get("data", [])
        if not response_data:
            break

        batch_min_utc = min(int(d["created_utc"]) for d in response_data)
        print(f"min batch utc {batch_min_utc}, {datetime.fromtimestamp(batch_min_utc, tz=timezone.utc)},  batch size {len(response_data)}")
        next_before = batch_min_utc - 1

        # Loop through the response dream data
        for dream_data in response_data:

            # If the created is before the start time skip
            if dream_data["created_utc"] == before:
                continue
            
            try:
                dream = Dream.from_response(dream_data)
            except Exception as e:
                print(f"error converting from resp {e}")
                continue

            # If the dream is None skip
            if dream is None:
                continue
            
            # Add the dream to the list of dreams
            all_dreams.append(dream)
            #print(before, len(all_dreams), max_posts)

        before = next_before

        print(f"sleep {COOL_DOWN}")
        time.sleep(COOL_DOWN)


    return all_dreams, before


def fetch_new_dreams(start_after, subreddit="dreams"):
    import requests

    payload = {
        'api_key': '918e225bc92c4727c785d08377bccf81', 
        'url': 'https://reddit.com/r/dreams/new.json', 
        'output_format': 'json', 
        'autoparse': 'true' 
    }
    r = requests.get('https://api.scraperapi.com/', params=payload)
    print(r.text)


if __name__ == "__main__":
    #fetch_old_dreams()
    fetch_new_dreams(12)