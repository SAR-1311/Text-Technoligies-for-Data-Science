import time

import requests

try:
    from .dream import Dream
except ImportError:
    from dream import Dream


COOL_DOWN = 3
SUBREDDIT = "dreams"


def get_redit_info():
    pass


def fetch_old_dreams(start_before=None, max_posts=95) -> tuple[list[Dream], int | None]:

    # The url to get the reddit posts
    base_url = "https://api.pullpush.io/reddit/search/submission"

    # The dreams we are to upload
    before = start_before
    all_dreams: list[Dream] = []

    while len(all_dreams) < max_posts:
        # The params to get the reddit posts
        params = {
            "subreddit": SUBREDDIT,
            "size": 50,
            "sort": "desc",
            "sort_type": "created_utc",
        }

        # If we have provided a start_before timestamp, add it to the params
        if before:
            params["before"] = before

        # Get the reddit response data
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        data = response.json()
    

        # If there is no dream data break
        response_data = data.get("data", [])
        if not response_data:
            break

        # Loop through the response dream data
        for dream_data in response_data:

            # If the created is before the start time skip
            if dream_data["created_utc"] == before:
                continue
            
            try:
                dream = Dream.from_response(dream_data)
            except:
                continue

            # If the dream is None skip
            if dream is None:
                continue
            
            # Add the dream to the list of dreams
            all_dreams.append(dream)
            before = dream_data["created_utc"] - 1
            print(before, len(all_dreams), max_posts)

        print(f"sleep {COOL_DOWN}")
        time.sleep(COOL_DOWN)


    return all_dreams, before

if __name__ == "__main__":
    fetch_old_dreams()
