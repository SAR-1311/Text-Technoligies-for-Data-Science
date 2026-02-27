from firebase_admin import initialize_app, firestore, credentials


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
    def get_doc_earliest(cls):
        cls._init()
        return int(cls.get_live_data_doc_dict().get("earliest").timestamp())



if __name__ == "__main__":
    db = FirebaseDB.get_db()
    data = FirebaseDB.get_scraper_data()
    docref = FirebaseDB.get_live_data_doc_ref()
    docdict = FirebaseDB.get_live_data_doc_dict()

    print(f"{db} | {data}  | {docref} | {docdict}")

