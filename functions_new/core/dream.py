import datetime
import json

import numpy as np
from dataclasses import dataclass
from datetime import datetime, timezone


def to_sql_str(embedding: np.array) -> str:
    return "[" + ",".join(map(str, embedding.tolist())) + "]"


@dataclass
class Dream:

    #                 "id": post.get("id"),
    #                 "title": title,
    #                 "body": txt,
    #                 "content": content,
    #                 "subreddit": subreddit,
    #                 "created_utc": post["created_utc"],
    #                 "date": datetime.fromtimestamp(post["created_utc"], tz=timezone.utc),
    #                 "score": post.get("score"),
    #                 "author": post.get("author"),
    #                 "num_comments": post.get("num_comments"),
    #                 "url": post.get("url"),
    #                 "over_18": post.get("over_18"),
    #                 "uploaded": False,

    dream_id: str
    title: str
    body: str
    content: str
    subreddit: str
    created_utc: int
    date: str
    score: int
    author: str
    num_comments: int
    url: str
    over_18: bool
    uploaded: bool

    # Either list[float] or None
    embedding_str: str = None

    def add_embedding(self, embedding: np.array):
        self.embedding_str = to_sql_str(embedding)

    @classmethod
    def from_response(cls, dream_data):

        # Get the post's text
        txt = dream_data.get("selftext", "").strip()
        # if txt in ("[removed]", "[deleted]"):
        #     continue

        # If the dream is deleted throw an error
        if txt in ("[removed]", "[deleted]"):
            return None

        # Get the title and content
        title = dream_data.get("title", "").strip()
        content = f"{title}\n\n{txt}"

        return cls(
            dream_id=dream_data.get("id"),
            title=title,
            body=txt,
            content=content,
            subreddit=dream_data.get("subreddit"),
            created_utc=dream_data["created_utc"],
            date=datetime.fromtimestamp(dream_data["created_utc"], tz=timezone.utc),
            score=dream_data.get("score"),
            author=dream_data.get("author"),
            num_comments=dream_data.get("num_comments"),
            url=dream_data.get("url"),
            over_18=dream_data.get("over_18"),
            uploaded=False,
        )

    def to_db_insert(self):
        return (
            self.dream_id,
            self.title,
            self.body,
            self.content,
            self.author,
            self.score,
            self.date,
            self.over_18,
            self.embedding_str,
            len(self.content),
            json.dumps({
                "subreddit": self.subreddit,
                "url": self.url,
                "num_comments": self.num_comments,
            })

        )