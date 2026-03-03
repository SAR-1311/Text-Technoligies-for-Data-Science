from firebase_admin import initialize_app, firestore, credentials
from datetime import datetime, timezone


class FirebaseDB:
    init = False
    cred = None
    app = None
    db = None

    @classmethod
    def _init(cls):
        if not cls.init:
            cls.cred = credentials.ApplicationDefault()
            cls.app = initialize_app(cls.cred)
            cls.db = firestore.client(database_id="default")
            cls.init = True

    @classmethod
    def get_db(cls):
        """returns the raw db object"""
        cls._init()
        return cls.db
    
    @classmethod
    def get_scraper_data(cls):
        """returns the "scraper_data" collection"""
        cls._init()
        return cls.get_db().collection("scraper_data")

    @classmethod
    def get_live_data_doc_ref(cls):
        """returns the "archive_data" doc from the collection"""
        cls._init()
        return cls.get_scraper_data().document("archive_data")

    @classmethod
    def get_live_data_doc_dict(cls):
        """returns the "archive_data" doc as a dict"""
        cls._init()
        return cls.get_live_data_doc_ref().get().to_dict()

    @classmethod
    def get_total_scraped(cls):
        cls._init()
        scraper_live_data_ref = cls.db.collection("scraper_data").document("archive_data")
        scraper_live_data_doc_dict = scraper_live_data_ref.get().to_dict()
        return scraper_live_data_doc_dict.get("total_scraped")

    @classmethod
    def get_doc_earliest(cls, subreddit=""):
        cls._init()
        try:
            earl = int(cls.get_live_data_doc_dict().get(f"earliest_{subreddit}").timestamp())
        except:
            earl = datetime.now(timezone.utc)
            cls.get_live_data_doc_ref().update({f"earliest_{subreddit}": earl})

        return earl

    @classmethod
    def get_doc_db_count_cache(cls):
        """returns cached count and cached timestamp"""
        cls._init()
        docref = cls.get_scraper_data().document("db_count_cache")
        docdict = docref.get().to_dict()
        count = docdict.get("count", 0)
        timestamp = docdict.get("update_time").timestamp()

        return count, timestamp

    @classmethod
    def set_doc_db_count_cache(cls, count, newT):
        cls._init()
        docref = cls.get_scraper_data().document("db_count_cache")
        docref.set({
            "count": count, 
            "update_time": datetime.fromtimestamp(newT, tz=timezone.utc)
            })



if __name__ == "__main__":
    db = FirebaseDB.get_db()
    data = FirebaseDB.get_scraper_data()
    docref = FirebaseDB.get_live_data_doc_ref()
    docdict = FirebaseDB.get_live_data_doc_dict()

    print(f"{db} | {data}  | {docref} | {docdict}")

